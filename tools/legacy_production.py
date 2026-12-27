"""Run installed-jar checks for legacy Fabric targets."""
import argparse
from datetime import datetime
import gzip
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import zipfile

from halo_production import (ROOT, WORK, cached_mod, classpath, configure_shader, digest, graphics_mods,
                             quiet_client, ui_mods, default_modes, run_client, verify_graphics)
import halo
import halo_report
import halo_isolated


CONFIG = "blue-archive-halo-config.json"
BEACONS = "blue-archive-halo-beacon-cache.json"


def world_version(client, mc):
    """Read DataVersion from the exact client already SHA-1 checked by classpath()."""
    with zipfile.ZipFile(client) as jar:
        info = json.loads(jar.read("version.json"))
    version = info.get("world_version")
    if info.get("id") != mc or type(version) is not int or not 0 < version < 2**31:
        raise ValueError(f"Invalid world version for {mc}: {client}")
    return version


def create_world(folder, data_version, *, version_name=None):
    """Minimal level.dat for Quick Play. No player saves, accounts or GUI automation."""
    def utf(value):
        data = value.encode()
        return struct.pack(">H", len(data)) + data

    def number(name, value):
        return b"\x03" + utf(name) + struct.pack(">i", value)

    def flag(name, value):
        return b"\x01" + utf(name) + bytes([value])

    def text(name, value):
        return b"\x08" + utf(name) + utf(value)

    def obj(name, inner):
        return b"\x0a" + utf(name) + inner + b"\x00"

    def dimension(name, preset):
        biome = text("type", "minecraft:the_end") if preset == "end" else (
            text("type", "minecraft:multi_noise") + text("preset", "minecraft:" + preset))
        generator = text("type", "minecraft:noise") + text("settings", "minecraft:" + preset)
        return obj("minecraft:" + name, text("type", "minecraft:" + name)
                   + obj("generator", generator + obj("biome_source", biome)))

    world = folder / "saves/HaloTest"
    world.mkdir(parents=True)
    dims = dimension("overworld", "overworld") + dimension("the_nether", "nether") + dimension("the_end", "end")
    settings = b"\x04" + utf("seed") + struct.pack(">q", 6117) + flag("generate_features", 0)
    data = (number("DataVersion", data_version) + number("version", 19133) + text("LevelName", "HaloTest")
            + number("GameType", 1) + flag("allowCommands", 1) + flag("initialized", 1)
            + number("SpawnX", 0) + number("SpawnY", 211) + number("SpawnZ", 25)
            + obj("GameRules", text("sendCommandFeedback", "false")) + obj("DragonFight", b""))
    world_gen = settings + obj("dimensions", dims)
    if version_name:
        storage = world / "data/minecraft"
        storage.mkdir(parents=True)
        payload = number("DataVersion", data_version) + obj("data", world_gen)
        (storage / "world_gen_settings.dat").write_bytes(gzip.compress(obj("", payload)))
        # 26.x checks Version.Id separately for file migrations before Quick Play.
        data += obj("Version", number("Id", data_version) + text("Name", version_name)
                    + text("Series", "main") + flag("Snapshot", 0))
    else:
        data += obj("WorldGenSettings", world_gen)
    (world / "level.dat").write_bytes(gzip.compress(obj("", obj("Data", data))))


def prepare(batch, cache, target, api, loader):
    # Use Loom's own intermediary mapping and jars for the selected MC, never named dev classes.
    mc = target["minecraft"]
    mapped = f"{mc}-net.fabricmc.yarn.{mc.replace('.', '_')}.{target['yarn']}-v2"
    loom = cache / "fabric-loom"
    tiny = loom / mc / "intermediary-v2.tiny"
    with tiny.open("rb") as stream:
        if stream.readline().strip() != b"tiny\t2\t0\tofficial\tintermediary":
            raise ValueError(f"Unexpected mapping: {tiny}")
    mapping = batch / "intermediary.jar"
    with zipfile.ZipFile(mapping, "w") as z:
        z.write(tiny, "mappings/mappings.tiny")
    with zipfile.ZipFile(loader) as z:
        libs = json.loads(z.read("fabric-installer.json"))["libraries"]["common"]
    mixin, = (dep["name"] for dep in libs if dep["name"].startswith("net.fabricmc:sponge-mixin:"))
    cp = [loader, cached_mod(cache, *mixin.split(":"))]
    for split in ("common", "clientonly"):
        directory = loom / "minecraftMaven/net/minecraft" / f"minecraft-{split}-intermediary"
        jar = directory / mapped / f"{directory.name}-{mapped}.jar"
        if not jar.is_file():
            raise FileNotFoundError(f"Missing Loom jar for {target['yarn']}: {jar}")
        cp.append(jar)
    with zipfile.ZipFile(api) as z:
        for name in z.namelist():
            if Path(name).name.startswith(("fabric-lifecycle-events-v1-", "fabric-api-base-")) and name.endswith(".jar"):
                jar = batch / Path(name).name
                jar.write_bytes(z.read(name))
                cp.append(jar)
    classes = batch / "classes"
    classes.mkdir()
    compile_log = subprocess.run(
        ["javac", "--release", "17", "-proc:none", "-encoding", "UTF-8", "-cp", os.pathsep.join(map(str, cp)),
         "-d", classes, ROOT / "tools/legacy-test/Probe.java", ROOT / "tools/legacy-test/NoCursorMixin.java",
         ROOT / "src/clientTest/java/test/HaloPixels.java", ROOT / "src/clientTest/java/test/HaloGraphics.java"],
        # javac can use the Windows code page for diagnostics even under PYTHONUTF8=1.
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="locale", errors="replace")
    if compile_log.returncode:
        raise ValueError(compile_log.stdout)
    driver = batch / "halo-probe.jar"
    with zipfile.ZipFile(driver, "w") as z:
        z.writestr("fabric.mod.json", json.dumps(dict(schemaVersion=1, id="halotest", version="1.0.0",
                   environment="client", mixins=["halotest.mixins.json"], entrypoints={"client": ["test.Probe"]})))
        z.write(ROOT / "src/clientTest/resources/halotest.mixins.json", "halotest.mixins.json")
        for file in classes.rglob("*.class"):
            z.write(file, file.relative_to(classes))
    return mapping, driver


def launch(folder, args, mode, runtime, binary, *, graphics="none", pack=None):
    environment = quiet_client(folder, "halo-probe.jar")
    cp, assets, index = runtime
    options = ["-Xmx2304m", "-XX:ActiveProcessorCount=4", "-Dfabric.development=false",
               "-Dhalo.baseline=" + str(bool(args.baseline)).lower(),
               "-Dhalo.ui=" + mode, "-Dhalo.jar=" + str(binary), "-Dhalo.graphics=" + graphics,
               "-cp", os.pathsep.join(map(str, cp)), "net.fabricmc.loader.impl.launch.knot.KnotClient",
               "--username", "HaloTest", "--version", args.mc, "--accessToken", "0", "--gameDir", str(folder),
               "--assetsDir", str(assets), "--assetIndex", index, "--width", "960", "--height", "540",
               "--quickPlaySingleplayer", "HaloTest"]
    if pack:
        options.insert(0, "-Dhalo.pack=" + pack)
    code = run_client(folder, options, args.java, environment, 360, getattr(args, "isolated", None))
    log = (folder / "run.log").read_text(errors="replace", encoding="utf8")
    return judge(folder, log, code, mode, graphics, args.baseline, pack)


def judge(folder, log, code, mode, graphics, baseline, pack=None):
    review = graphics == "shader" and f"HALOPROBE REVIEW {mode}" in log
    if "Mod blue-archive-halo provides a broken implementation of ModMenuApi" in log:
        raise ValueError("Mod Menu rejected the Halo entrypoint")
    if code or "HALOPROBE FAIL" in log or (not review and f"HALOPROBE PASS {mode}" not in log):
        raise ValueError(f"Game or probe failure (exit {code}), see run.log")
    shots = ["0000_beacon", "0001_player"]
    if graphics == "shader":
        shots.append("0002_backdrop")
    if graphics != "none":
        verify_graphics(log, "HALOPROBE GRAPHICS ", shots, graphics, pack)
    if ("load config failed" in log or (baseline and "load cache failed" in log)
            or any(f"Cannot {action} {file}" in log for action in ("read", "save") for file in (CONFIG, BEACONS))):
        raise ValueError("Failed to load or save Halo test data")
    if mode == "full":
        shots.append("ui")
    for shot in shots:
        if not (folder / f"screenshots/{shot}.png").stat().st_size:
            raise ValueError(f"Missing screenshot: {shot}")
    if mode == "full" and ("HALOPROBE OPEN hudHidden=true configUnchanged=true" not in log
            or not any("HALOPROBE CLOSED hudHidden=" in line and "saved=true" in line for line in log.splitlines())):
        raise ValueError("No evidence of correct HUD and save lifecycle")
    return "REVIEW" if review else "PASS"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mc", choices=[t["minecraft"] for t in halo.check(ROOT).values()
                                  if t["family"] == "fabric-legacy"])
    p.add_argument("jar", type=Path, help="the remapped release jar")
    p.add_argument("--headless", type=Path, help="matching Fabric Headless backend or bundle jar")
    p.add_argument("--java", default="java", help="absolute path to the game JVM")
    p.add_argument("--cache", type=Path, default=Path.home() / ".gradle/caches")
    p.add_argument("--libraries", type=Path, help="fallback launcher libraries; SHA-1 checked against Mojang")
    p.add_argument("--baseline", type=Path, help="old probe config/ directory with both saved JSON files")
    p.add_argument("--mode", choices=["bare", "direct", "menu", "full"], action="append",
                   help="direct: bare without beacon cache (opt-in)")
    halo_isolated.configure(p)
    args = p.parse_args()
    halo_isolated.validate(args)
    args.isolated = halo_isolated.settings(args)
    batch = WORK / ("legacy-" + args.mc) / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        return run(args, batch)
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        p.error(str(exc))


def run(args, batch, *, cases=None, expected_sha=None):
    mc, cache = args.mc, args.cache.resolve()
    target = halo.check(ROOT)["fabric-" + mc]
    props = halo.properties(ROOT / "gradle.properties")
    if cases is None:
        modes = args.mode or default_modes(target)
        cases = [(m, None) for m in modes]
    modes = [m for m, _ in cases if m not in ("iris-off", "shader")]
    if args.baseline and "direct" in modes:
        raise ValueError("direct mode cannot override a baseline fixture")
    if "full" in modes and not target.get("backend"):
        raise ValueError("no game backend configured for this target")
    if len(set(modes)) != len(modes):
        raise ValueError("duplicate mode")
    batch.mkdir(parents=True)
    print(batch, flush=True)

    loader_version, kotlin_version = props["loader_version"], props["fabric_kotlin_version"]
    api = cached_mod(cache, "net.fabricmc.fabric-api", "fabric-api", target["fabricApi"])
    libraries = args.libraries.resolve() if args.libraries else None
    mapping = driver = None
    sha = expected_sha or digest(args.jar)
    failed = False
    for i, (profile, pack) in enumerate(cases, 1):
        graphics = profile if profile in ("iris-off", "shader") else "none"
        mode = "bare" if profile == "direct" or graphics != "none" else profile
        folder = batch / f"{i:02d}-{profile}"
        (folder / "mods").mkdir(parents=True)
        (folder / "config").mkdir()
        result = dict(profile=profile, minecraft=mc, jar=args.jar.name, sha256=sha, mods=[], result="FAIL",
                      shader=pack.name if pack else None)
        try:
            result["runtime"] = "isolated" if getattr(args, "isolated", None) else "windows"
            ui = ui_mods(cache, target, props, mode, args.headless)
            result["loader"] = loader_version
            loader = cached_mod(cache, "net.fabricmc", "fabric-loader", loader_version)
            kotlin = cached_mod(cache, "net.fabricmc", "fabric-language-kotlin", kotlin_version)
            cp, assets, index = classpath(cache, loader, mc, libraries, isolated=getattr(args, "isolated", None))
            if driver is None:
                mapping, driver = prepare(batch, cache, target, api, loader)
            runtime = (cp[:-1] + [mapping, cp[-1]], assets, index)
            mods = [args.jar, driver, api, kotlin, *ui]
            if graphics != "none":
                if (pack is not None) != (profile == "shader"):
                    raise ValueError("Shader pack/profile mismatch")
                configure_shader(folder, pack)
                if pack:
                    result["shader_sha256"] = digest(folder / "shaderpacks" / pack.name)
                mods.extend(graphics_mods(args.deps))
            for jar in mods:
                shutil.copyfile(jar, folder / "mods" / jar.name)
                result["mods"].append(jar.name)
            binary = folder / "mods" / args.jar.name
            if digest(binary) != sha:
                raise ValueError("Candidate changed")
            create_world(folder, world_version(cp[-1], mc))
            fixture = args.baseline or ROOT / "src/clientTest/config"
            copied = {}
            for file in ([CONFIG, BEACONS] if args.baseline else [CONFIG]):
                path = folder / "config" / file
                shutil.copyfile(fixture / file, path)
                copied[file] = path.stat().st_mtime_ns
            config = folder / "config" / CONFIG
            if profile == "direct":
                settings = json.loads(config.read_text(encoding="utf8"))
                settings["special"]["clientCache"] = False
                config.write_text(json.dumps(settings), encoding="utf8")
            (folder / "options.txt").write_text(
                "renderDistance:5\nsimulationDistance:5\nmaxFps:60\npauseOnLostFocus:false\n"
                "enableVsync:false\ntutorialStep:none\nonboardAccessibility:false\nguiScale:2\n", encoding="ascii")
            status = launch(folder, args, mode, runtime, binary, graphics=graphics, pack=result["shader"])
            if profile == "direct" and json.loads(config.read_text(encoding="utf8"))["special"].get("clientCache") is not False:
                raise ValueError("Direct test did not preserve clientCache=false")
            if args.baseline:
                for name in (CONFIG, BEACONS):
                    if (folder / "config" / name).stat().st_mtime_ns == copied[name]:
                        raise ValueError(f"Fixture not saved: {name}")
                    old = json.loads((fixture / name).read_text(encoding="utf-8-sig"))
                    saved = json.loads((folder / "config" / name).read_text(encoding="utf8"))
                    if name == CONFIG:
                        old.get("special", {}).pop("bonus", None)
                    if old != saved:
                        raise ValueError(f"Changed fixture: {name}")
                result["baseline"] = {file: digest(fixture / file) for file in (CONFIG, BEACONS)}
            reason = "关闭信标缓存后，信标及玩家光环检查通过" if profile == "direct" else "光环与入口检查通过"
            if mode == "full":
                reason += "，配置页开关、HUD 恢复与保存时机正常"
            if args.baseline:
                reason += "，配置与信标缓存读写一致"
            if status == "REVIEW":
                reason = "已确认光影启用，颜色阈值未通过，请对照截图人工判断"
            result.update(result=status, reason=reason)
        except (ValueError, OSError, subprocess.TimeoutExpired, zipfile.BadZipFile) as exc:
            if isinstance(exc, FileNotFoundError) and not (folder / "run.log").exists():
                result["result"] = "BLOCKED"
            failed = True
            result["reason"] = str(exc)
        (folder / "case.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
        (batch / "report.html").write_text(halo_report.render(batch, halo_report.collect(batch)), encoding="utf8")
        print(profile, result["result"], result["reason"], flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
