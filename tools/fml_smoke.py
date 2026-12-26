"""Run a native Forge/NeoForge production smoke test. Linux/Xvfb only, no desktop fallback."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
from string import Template
import subprocess
import zipfile

import fml
import halo
import halo_isolated
from halo_production import ROOT, WORK, digest
from legacy_production import CONFIG, create_world, world_version

PROBE = ROOT / "tools/fml-test"
MAIN = "cpw.mods.bootstraplauncher.BootstrapLauncher"


def profile_id(target):
    version = target["loaderVersion"]
    if target["loader"] == "forge":
        return "forge-" + target["minecraft"] + "-" + version
    return "neoforge-" + version


def runtime(folder, instance, cache, target, offline):
    """Read only installed profile/libraries, never launcher accounts, saves or user mods."""
    mc = target["minecraft"]
    profile = profile_id(target)
    info = json.loads((instance / "versions" / profile / (profile + ".json")).read_bytes())
    if info["inheritsFrom"] != mc or info["mainClass"] != MAIN:
        raise ValueError("Wrong installed FML profile")
    libs = (instance / "libraries").resolve()
    loom = cache / "fabric-loom"
    vanilla = json.loads((loom / mc / "mojang_minecraft_info.json").read_bytes())
    client = loom / mc / "minecraft-client.jar"
    if vanilla["id"] != mc or digest(client, "sha1") != vanilla["downloads"]["client"]["sha1"]:
        raise ValueError("Wrong Minecraft client")
    create_world(folder, world_version(client, mc))
    assets = loom / "assets"
    index = mc + "-" + vanilla["assetIndex"]["id"]
    if not (assets / "indexes" / (index + ".json")).is_file():
        raise FileNotFoundError("Missing asset index: " + index)

    cp = []
    seen = set()
    for dep in info["libraries"] + vanilla["libraries"]:
        rules = dep.get("rules")
        if rules and not any(r.get("os", {}).get("name") == "linux" and r["action"] == "allow" for r in rules):
            continue
        group, artifact, _, *classifier = dep["name"].split(":")
        key = (group, artifact, *classifier)
        if key in seen or "aarch" in dep["name"]:
            continue
        seen.add(key)
        data = dep["downloads"]["artifact"]
        jar = libs / data["path"]
        if not jar.is_file() and rules:
            jar = halo_isolated.native_library(WORK / "linux-libs", data, offline)
        if digest(jar, "sha1") != data["sha1"]:
            raise ValueError("Wrong library hash: " + str(jar))
        cp.append(jar)

    jvm = [Template(s).substitute(version_name=mc, library_directory="fml-libraries", classpath_separator=":")
           for s in info["arguments"]["jvm"]]
    game = info["arguments"]["game"]
    neo = target["loader"] == "neoforge"
    if (game[game.index("--fml.mcVersion") + 1] != mc
            or game[game.index("--fml.neoForgeVersion" if neo else "--fml.forgeVersion") + 1] != target["loaderVersion"]
            or game[game.index("--launchTarget") + 1] != "forgeclient"):
        raise ValueError("Wrong installed FML game arguments")
    mapping = game[game.index("--fml.neoFormVersion" if neo else "--fml.mcpVersion") + 1]
    # BootstrapLauncher opens the patched client by Maven path, not as a classpath jar.
    group = "net/neoforged" if neo else "net/minecraftforge"
    version = profile.split("-", 1)[1]
    extras = []

    def stage(rel):
        src = (libs / rel).resolve()
        dst = folder / "fml-libraries" / src.relative_to(libs)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        return src

    def add(group, name, version, suffix=""):
        extras.append(stage(f"{group}/{name}/{version}/{name}-{version}{suffix}.jar"))

    for item in jvm[jvm.index("-p") + 1].split(":"):
        module = stage(Path(item).relative_to("fml-libraries"))
        # BootstrapLauncher 2 rejects module-path jars repeated on a relocated classpath.
        if neo:
            cp.remove(module)
    for suffix in ("-client", "-universal"):
        add(group, target["loader"], version, suffix)
    for suffix in ("-srg", "-extra"):
        add("net/minecraft", "client", mc + "-" + mapping, suffix)
    if not neo:
        for name in ("fmlcore", "javafmllanguage", "lowcodelanguage", "mclanguage"):
            add(group, name, version)
    compile_probe(folder, target, extras + cp)
    return ["-Xmx2304m", "-XX:ActiveProcessorCount=4", *jvm, "-cp", os.pathsep.join(map(str, cp)),
            MAIN, *game, "--username", "HaloTest", "--version", mc, "--accessToken", "0",
            "--gameDir", str(folder), "--assetsDir", str(assets), "--assetIndex", index,
            "--width", "960", "--height", "540", "--quickPlaySingleplayer", "HaloTest"]


def compile_probe(folder, target, cp):
    """Private test mod, compiled against installed SRG/Mojang names without Halo or any Kotlin jar."""
    neo = target["loader"] == "neoforge"
    src = (ROOT / "tools/legacy-test/NoCursorMixin.java").read_text(encoding="utf8")
    guard = folder / "NoCursorMixin.java"
    guard.write_text(src.replace("net.minecraft.class_3675", "com.mojang.blaze3d.platform.InputConstants")
                     .replace("class_3675", "InputConstants")
                     .replace("method_15984", "grabOrReleaseMouse" if neo else "m_84833_"), encoding="utf8")
    classes = folder / "classes"
    classes.mkdir()
    cmd = ["javac", "--release", "21" if neo else "17", "-proc:none", "-encoding", "UTF-8",
           "-cp", os.pathsep.join(map(str, cp)), "-d", classes, PROBE / target["loader"] / "Driver.java",
           PROBE / "Probe.java", guard, ROOT / "src/clientTest/java/test/HaloPixels.java"]
    with (folder / "javac.log").open("wb") as stream:
        subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not (classes / "test/mixin/NoCursorMixin.class").is_file():
        raise ValueError("Missing cursor guard")
    with zipfile.ZipFile(folder / "mods/halo-probe.jar", "x") as jar:
        jar.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 34 if neo else 15, "description": "Halo test"}}))
        for p in classes.rglob("*.class"):
            jar.write(p, p.relative_to(classes))
        toml = ('modLoader="javafml"\nloaderVersion="[' + target["fmlMajor"] + ',)"\nlicense="MIT"\n'
                '[[mods]]\nmodId="halotest"\nversion="1.0.0"\ndisplayName="Halo test"\n')
        if neo:
            toml += '[[mixins]]\nconfig="halotest.mixins.json"\n'
        else:
            jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nMixinConfigs: halotest.mixins.json\r\n\r\n")
        jar.writestr(fml.NEO_TOML if neo else fml.FORGE_TOML, toml)
        jar.writestr("halotest.mixins.json", json.dumps({"required": True, "minVersion": "0.8",
                     "package": "test.mixin", "compatibilityLevel": "JAVA_17", "client": ["NoCursorMixin"]}))


def verify_result(folder, mode, code):
    log = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    required = [halo_isolated.MARKER, "OpenAL initialized on device No Output", "HALOTEST CURSOR suppressed",
                "FMLPROBE GuiEntry count=1", "FMLPROBE nativeMenu=" + str(mode == "full").lower(),
                "FMLPROBE saved/reloaded HUD restored", "FMLPROBE PASS " + mode]
    if code or "FMLPROBE FAIL" in log or not all(token in log for token in required):
        raise ValueError(f"Native client failed ({code}); see {folder / 'run.log'}")
    shots = folder / "screenshots"
    if not all((shots / name).is_file() for name in ("beacon.png", "player.png")) or (
            (shots / "ui.png").is_file() != (mode == "full")):
        raise ValueError("Missing or unexpected native screenshot")
    # The fixture deliberately specifies four default values. Serialization may omit
    # those, but must not drop a ring or reset any of the non-default settings.
    saved = json.loads((folder / "config" / CONFIG).read_bytes())
    saved["special"].setdefault("clientCache", True)
    saved["special"].setdefault("enablePlayerHalos", True)
    saved["levels"]["1"][0]["sampler"].setdefault("height", 1)
    saved["players"]["HaloTest"][0]["style"].setdefault("maxAlpha", 1)
    if saved != json.loads((ROOT / "src/clientTest/config" / CONFIG).read_bytes()):
        raise ValueError("Native config round trip changed the test fixture")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=["forge-1.20.1", "neoforge-1.21.1"])
    p.add_argument("mode", choices=["full", "headless"])
    p.add_argument("--instance", type=Path, required=True, help="trusted installed client with versions/ and libraries/")
    p.add_argument("--mod", action="append", type=Path, required=True, help="UI bundle or runtime jar (repeatable)")
    p.add_argument("--cache", type=Path, default=Path.home() / ".gradle/caches")
    p.add_argument("--linux-root", default="/")
    p.add_argument("--wsl-distro", default="Ubuntu")
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    target = halo.check(ROOT)[args.target]
    binary, version = halo.binary_path(ROOT, args.target, target)
    halo.inspect_binary(ROOT, binary, version, target)
    folder = WORK / "fml" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + args.target + "-" + args.mode)
    print(folder, flush=True)
    (folder / "mods").mkdir(parents=True)
    (folder / "config").mkdir()
    for mod in [binary, *args.mod]:
        dest = folder / "mods" / mod.name
        if dest.exists() or mod.suffix != ".jar" or mod.name == "halo-probe.jar":
            raise ValueError("Unexpected or duplicate mod: " + mod.name)
        shutil.copyfile(mod, dest)
    shutil.copyfile(ROOT / "src/clientTest/config" / CONFIG, folder / "config" / CONFIG)
    (folder / "options.txt").write_text(
        "renderDistance:5\nsimulationDistance:5\nmaxFps:60\npauseOnLostFocus:false\nenableVsync:false\n"
        "tutorialStep:none\nonboardAccessibility:false\nguiScale:2\nfullscreen:false\n"
        "soundCategory_master:0.0\nsoundCategory_music:0.0\n", encoding="ascii")
    opts = runtime(folder, args.instance, args.cache, target, args.offline)
    opts.insert(0, "-Dhalo.full=" + str(args.mode == "full").lower())
    isolated = halo_isolated.Settings(args.wsl_distro, args.linux_root, args.offline)
    code = halo_isolated.launch(folder, opts, isolated, 300)
    verify_result(folder, args.mode, code)
    print("PASS", args.target, args.mode, digest(folder / "mods" / binary.name))


if __name__ == "__main__":
    main()
