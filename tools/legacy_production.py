"""Run the optional UI matrix on a Fabric 1.20.1 or 1.21.1 release jar (Windows x64)."""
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

from halo_production import ROOT, WORK, classpath, digest
import halo_report


# DataVersion, Fabric API, Mod Menu.
TARGETS = {"1.20.1": (3465, "0.92.6+1.20.1", "7.2.2"), "1.21.1": (3955, "0.116.4+1.21.1", "11.0.0")}
# Core and backend must move together. Keep the no-UI clients on the pre-upgrade runtime.
BASE_RUNTIME = ("0.19.3", "1.13.12+kotlin.2.4.0")
UI_STACK = {
    "1.20.1": ("v1.0.0-alpha.34", "v1.0.0-alpha.21", ("0.19.5", "1.14.1+kotlin.2.4.20")),
    "1.21.1": ("v1.0.0-alpha.32", "v1.0.0-alpha.18", BASE_RUNTIME),
}
CONFIG = "blue-archive-halo-config.json"
BEACONS = "blue-archive-halo-beacon-cache.json"


def create_world(folder, mc):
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
    data = (number("DataVersion", TARGETS[mc][0]) + number("version", 19133) + text("LevelName", "HaloTest")
            + number("GameType", 1) + flag("allowCommands", 1) + flag("initialized", 1)
            + number("SpawnX", 0) + number("SpawnY", 211) + number("SpawnZ", 25)
            + obj("GameRules", text("sendCommandFeedback", "false")) + obj("DragonFight", b"")
            + obj("WorldGenSettings", settings + obj("dimensions", dims)))
    (world / "level.dat").write_bytes(gzip.compress(obj("", obj("Data", data))))


def prepare(batch, cache, mc, api, loader):
    # Use Loom's own intermediary mapping and jars for the selected MC, never named dev classes.
    loom = cache / "fabric-loom"
    tiny = loom / mc / "intermediary-v2.tiny"
    with tiny.open("rb") as stream:
        if stream.readline().strip() != b"tiny\t2\t0\tofficial\tintermediary":
            raise ValueError(f"Unexpected mapping: {tiny}")
    mapping = batch / "intermediary.jar"
    with zipfile.ZipFile(mapping, "w") as z:
        z.write(tiny, "mappings/mappings.tiny")
    cp = [loader]
    for split in ("common", "clientonly"):
        directory = loom / "minecraftMaven/net/minecraft" / f"minecraft-{split}-intermediary"
        matches = list(directory.glob(f"{mc}-net.fabricmc.yarn.*-v2/*.jar"))
        if len(matches) != 1:
            raise ValueError(f"Need one cached Yarn {mc} {split} jar: {matches}")
        cp.append(matches[0])
    with zipfile.ZipFile(api) as z:
        for name in z.namelist():
            if Path(name).name.startswith(("fabric-lifecycle-events-v1-", "fabric-api-base-")) and name.endswith(".jar"):
                jar = batch / Path(name).name
                jar.write_bytes(z.read(name))
                cp.append(jar)
    classes = batch / "classes"
    classes.mkdir()
    compile_log = subprocess.run(
        ["javac", "--release", "17", "-proc:none", "-cp", os.pathsep.join(map(str, cp)),
         "-d", classes, ROOT / "tools/legacy-test/Probe.java", ROOT / "src/clientTest/java/test/HaloPixels.java"],
        creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if compile_log.returncode:
        raise ValueError(compile_log.stdout)
    driver = batch / "halo-probe.jar"
    with zipfile.ZipFile(driver, "w") as z:
        z.writestr("fabric.mod.json", json.dumps(dict(schemaVersion=1, id="halotest", version="1.0.0",
                   environment="client", entrypoints={"client": ["test.Probe"]})))
        for file in classes.rglob("*.class"):
            z.write(file, file.relative_to(classes))
    return mapping, driver


def launch(folder, args, mode, runtime, binary):
    cp, assets, index = runtime
    options = ["-Xmx2304m", "-XX:ActiveProcessorCount=4", "-Dfabric.development=false",
               "-Dhalo.ui=" + mode, "-Dhalo.jar=" + str(binary),
               "-cp", os.pathsep.join(map(str, cp)), "net.fabricmc.loader.impl.launch.knot.KnotClient",
               "--username", "HaloTest", "--version", args.mc, "--accessToken", "0", "--gameDir", str(folder),
               "--assetsDir", str(assets), "--assetIndex", index, "--width", "960", "--height", "540",
               "--quickPlaySingleplayer", "HaloTest"]
    argfile = folder / "launch.args"
    argfile.write_text("".join('"' + s.replace("\\", "/") + '"\n' for s in options), encoding="utf8")
    with (folder / "run.log").open("wb") as log:
        proc = subprocess.run([args.java, "@" + str(argfile)], cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW, timeout=360)
    log = (folder / "run.log").read_text(errors="replace", encoding="utf8")
    if proc.returncode or f"HALOPROBE PASS {mode}" not in log or "HALOPROBE FAIL" in log:
        raise ValueError(f"Game or probe failure (exit {proc.returncode}), see run.log")
    if "load config failed" in log or (args.baseline and "load cache failed" in log):
        raise ValueError("Failed to load existing fixture")
    if mode == "full" and not (folder / "screenshots/ui.png").stat().st_size:
        raise ValueError("Missing UI screenshot")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mc", choices=TARGETS)
    p.add_argument("jar", type=Path, help="the remapped release jar")
    p.add_argument("--java", default="java", help="absolute path to the game JVM")
    p.add_argument("--cache", type=Path, default=Path.home() / ".gradle/caches")
    p.add_argument("--libraries", type=Path, help="fallback launcher libraries; SHA-1 checked against Mojang")
    p.add_argument("--baseline", type=Path, help="old probe config/ directory with both saved JSON files")
    p.add_argument("--mode", choices=["bare", "menu", "full"], action="append", help="default: all three")
    args = p.parse_args()
    if os.name != "nt":
        p.error("requires Windows x64")
    mc, cache = args.mc, args.cache.resolve()
    modes = args.mode or ["bare", "menu", "full"]
    if len(set(modes)) != len(modes):
        p.error("duplicate mode")
    batch = WORK / ("legacy-" + mc) / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    batch.mkdir(parents=True)
    print(batch, flush=True)

    def lib(group, name, version):
        folder = cache / "modules-2/files-2.1" / group / name / version
        for jar in folder.glob(f"*/{name}-{version}.jar"):
            if digest(jar, "sha1") == jar.parent.name.zfill(40):
                return jar
        raise ValueError(f"Missing or corrupt dependency: {folder}")

    _, fabric, menu = TARGETS[mc]
    core, backend, ui_runtime = UI_STACK[mc]
    api = lib("net.fabricmc.fabric-api", "fabric-api", fabric)
    libraries = args.libraries.resolve() if args.libraries else None
    mapping = driver = None
    sha = digest(args.jar)
    failed = False
    for i, mode in enumerate(modes, 1):
        folder = batch / f"{i:02d}-{mode}"
        (folder / "mods").mkdir(parents=True)
        (folder / "config").mkdir()
        result = dict(profile=mode, minecraft=mc, jar=args.jar.name, sha256=sha, mods=[], result="FAIL")
        try:
            loader_version, kotlin_version = ui_runtime if mode == "full" else BASE_RUNTIME
            result["loader"] = loader_version
            loader = lib("net.fabricmc", "fabric-loader", loader_version)
            kotlin = lib("net.fabricmc", "fabric-language-kotlin", kotlin_version)
            cp, assets, index = classpath(cache, loader, mc, libraries)
            if driver is None:
                mapping, driver = prepare(batch, cache, mc, api, loader)
            runtime = (cp[:-1] + [mapping, cp[-1]], assets, index)
            mods = [args.jar, driver, api, kotlin]
            if mode != "bare":
                mods.append(lib("com.terraformersmc", "modmenu", menu))
            if mode == "full":
                mods.extend([lib("com.github.2894638479", "KotlinMCUI", core),
                             lib("com.github.2894638479", "KotlinMCUI-backend", backend + "-fabric-" + mc)])
            for jar in mods:
                shutil.copyfile(jar, folder / "mods" / jar.name)
                result["mods"].append(jar.name)
            binary = folder / "mods" / args.jar.name
            if digest(binary) != sha:
                raise ValueError("Candidate changed")
            create_world(folder, mc)
            fixture = args.baseline or ROOT / "src/clientTest/config"
            for file in ([CONFIG, BEACONS] if args.baseline else [CONFIG]):
                shutil.copyfile(fixture / file, folder / "config" / file)
            (folder / "options.txt").write_text(
                "renderDistance:5\nsimulationDistance:5\nmaxFps:60\npauseOnLostFocus:false\n"
                "enableVsync:false\ntutorialStep:none\nonboardAccessibility:false\nguiScale:2\n", encoding="ascii")
            launch(folder, args, mode, runtime, binary)
            if args.baseline:
                for name in (CONFIG, BEACONS):
                    old = json.loads((fixture / name).read_text(encoding="utf8"))
                    saved = json.loads((folder / "config" / name).read_text(encoding="utf8"))
                    if old != saved:
                        raise ValueError(f"Changed fixture: {name}")
            result.update(result="PASS", reason="光环与入口检查通过" + ("，配置页截图见 screenshots/ui.png" if mode == "full" else ""))
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            failed = True
            result["reason"] = str(exc)
        (folder / "case.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
        (batch / "report.html").write_text(halo_report.render(batch, halo_report.collect(batch)), encoding="utf8")
        print(mode, result["result"], result["reason"], flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
