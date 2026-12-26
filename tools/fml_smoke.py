"""Run a native Forge/NeoForge production smoke test. Linux/Xvfb only, no desktop fallback."""
import argparse
from datetime import datetime
import json
import os
import re
from pathlib import Path
import shutil
from string import Template
import subprocess
import zipfile

import fml
import fml_render
import forge_client
import halo
import halo_isolated
import halo_report
from halo_production import ROOT, WORK, cached_mod, configure_shader, digest
from legacy_production import CONFIG, create_world, world_version

PROBE = ROOT / "tools/fml-test"
MAIN = "cpw.mods.bootstraplauncher.BootstrapLauncher"
MODERN_MAIN = "net.neoforged.fml.startup.Client"
FORGE_MAIN = "net.minecraftforge.bootstrap.ForgeBootstrap"


def pack_formats(version):
    """Forge reads our mod as both a resource pack and a data pack."""
    if "resource_major" in version:
        # Since 1.21.9 an integer upper bound includes all minor revisions.
        return {"min_format": version["resource_major"], "max_format": version["data_major"]}
    resource, data = version["resource"], version["data"]
    formats = {"pack_format": resource}
    if data != resource:
        formats["supported_formats"] = [resource, data]
    return formats


def forge_args(info, target):
    """Forge 49+ installs both game jars on the classpath instead of the 47 module path."""
    mc, version = target["minecraft"], target["loaderVersion"]
    game = ["--launchTarget", "forge_client"]
    jvm = ["-Djava.net.preferIPv6Addresses=system"]
    if target["family"] == "forge-modern":
        jvm.append("-XX:+UseCompactObjectHeaders")
    if (target["loader"] != "forge" or not target.get("forgeBootstrap")
            or info.get("id") != profile_id(target) or info.get("inheritsFrom") != mc
            or info.get("mainClass") != FORGE_MAIN or info.get("arguments") != dict(game=game, jvm=jvm)):
        raise ValueError("Wrong ForgeBootstrap profile")
    prefix = f"net.minecraftforge:forge:{mc}-{version}:"
    names = [d["name"] for d in info["libraries"] if d["name"].startswith("net.minecraftforge:forge:")]
    if sorted(names) != [prefix + "client", prefix + "universal"]:
        raise ValueError("Wrong ForgeBootstrap client or universal jar")
    extras = [d["name"] for d in info["libraries"] if d["name"].startswith("io.github.llamalad7:mixinextras-forge:")]
    expected = 1 if int(target["fmlMajor"]) >= 60 else 0
    if len(extras) != expected:
        raise ValueError("Wrong ForgeBootstrap MixinExtras provider")
    return jvm, game


def neo_startup(target):
    """NeoForge FML 10 changed the launcher before the client jar layout changed."""
    return target["loader"] == "neoforge" and int(target["fmlMajor"]) >= 10


def merged_client(target):
    return neo_startup(target) and target["minecraft"] != "1.21.9"


def modern_args(info, target):
    """FML 10 and 11 use Client without a bootstrap module path."""
    mc, version = target["minecraft"], target["loaderVersion"]
    if (info.get("id") != profile_id(target) or info.get("inheritsFrom") != mc
            or info.get("mainClass") != MODERN_MAIN or not neo_startup(target)):
        raise ValueError("Wrong FML startup client")
    game = info["arguments"]["game"]
    mapping = r"[0-9]{8}[.][0-9]{6}" if target["fmlMajor"] == "10" else r"[0-9]+"
    prefix = ["--fml.neoForgeVersion", version, "--fml.mcVersion", mc, "--fml.neoFormVersion"]
    if (not isinstance(game, list) or len(game) != 6 or game[:5] != prefix
            or not isinstance(game[5], str) or not re.fullmatch(mapping, game[5])):
        raise ValueError("Wrong FML startup game arguments")
    jvm = info["arguments"]["jvm"]
    if jvm != ["-Djava.net.preferIPv6Addresses=system", "-DlibraryDirectory=${library_directory}",
               "--add-opens", "java.base/java.lang.invoke=ALL-UNNAMED",
               "--add-exports", "jdk.naming.dns/com.sun.jndi.dns=java.naming"]:
        raise ValueError("Unexpected FML startup JVM arguments")
    return [Template(arg).substitute(library_directory="fml-libraries") for arg in jvm], game


def bootstrap_args(info, target):
    """Forge 47 and NeoForge FML 3–9 use BootstrapLauncher and a split client."""
    mc, version = target["minecraft"], target["loaderVersion"]
    neo = target["loader"] == "neoforge"
    if (info.get("id") != profile_id(target) or info.get("inheritsFrom") != mc
            or info.get("mainClass") != MAIN or neo_startup(target) or target.get("forgeBootstrap")):
        raise ValueError("Wrong installed bootstrap profile")
    game = info["arguments"]["game"]
    launch = "neoforgeclient" if neo and int(target["fmlMajor"]) >= 6 else "forgeclient"
    if not isinstance(game, list) or not all(isinstance(s, str) for s in game):
        raise ValueError("Invalid bootstrap game arguments")
    options = dict(zip(game[::2], game[1::2]))
    if len(game) != 2 * len(options) or options.get("--launchTarget") != launch or options.get("--fml.mcVersion") != mc:
        raise ValueError("Wrong installed FML game arguments")
    if neo:
        if (options.get("--fml.neoForgeVersion") != version
                or not re.fullmatch(target["fmlMajor"] + r"[.][0-9]+[.][0-9]+", options.get("--fml.fmlVersion", ""))):
            raise ValueError("Wrong NeoForge or FML version")
    elif options.get("--fml.forgeVersion") != version or options.get("--fml.forgeGroup") != "net.minecraftforge":
        raise ValueError("Wrong Forge group or version")
    mapping = options.get("--fml.neoFormVersion" if neo else "--fml.mcpVersion", "")
    if len(options) != 5 or not re.fullmatch(r"[0-9]{8}[.][0-9]{6}", mapping):
        raise ValueError("Wrong mapping version or bootstrap options")
    jvm = [Template(s).substitute(version_name=mc, library_directory="fml-libraries", classpath_separator=":")
           for s in info["arguments"]["jvm"]]
    if ("-DlibraryDirectory=fml-libraries" not in jvm or jvm.count("-p") != 1
            or jvm.index("-p") == len(jvm) - 1):
        raise ValueError("Expected a bootstrap module path")
    modules = jvm[jvm.index("-p") + 1].split(":")
    if any(not m.startswith("fml-libraries/") or not m.endswith(".jar") or ".." in Path(m).parts for m in modules):
        raise ValueError("Invalid bootstrap module path")
    return jvm, game


def profile_id(target):
    version = target["loaderVersion"]
    if target.get("forgeBootstrap"):
        return target["minecraft"] + "-forge-" + version
    if target["loader"] == "forge":
        return "forge-" + target["minecraft"] + "-" + version
    return "neoforge-" + version


EVENT_STAGES = {"event", "enum", "typed"}
STAGE_CLASS = fml_render.STAGE


def event_runtime(cache):
    """Use the build's plain Kotlin stdlib, not a language provider or a UI bundle."""
    pin = (ROOT / "gradle/halo-kotlin-plugins.gradle").read_text(encoding="utf8")
    versions = re.findall(r"(?m)^def kotlinVersion = '([0-9.]+)'$", pin)
    if len(versions) != 1:
        raise ValueError("Expected one pinned Kotlin compiler version for the event probe")
    return cached_mod(cache, "org.jetbrains.kotlin", "kotlin-stdlib", versions[0])


def supports_pass_check(target):
    return target["family"] in halo.FML and target.get("levelStage") in EVENT_STAGES | {"pass", "queued", "modern"}


def pass_payload(target):
    """Isolate the verified dispatch code, never the full mod or backend."""
    if not supports_pass_check(target):
        raise ValueError("Dispatch check needs a supported native render stage")
    name = target["loader"] + "-" + target["minecraft"]
    path, version = halo.binary_path(ROOT, name, target)
    halo.inspect_binary(ROOT, path, version, target)
    with zipfile.ZipFile(path) as jar:
        if target["levelStage"] in EVENT_STAGES:
            # Use the production bus subscription and its exact tick conversion.
            stage = jar.read(STAGE_CLASS)
            result = {STAGE_CLASS: stage}
            for helper in ("ForgeEventsKt", "TickProgressKt"):
                path = f"{halo.PACKAGE}/{helper}"
                if path.encode() in stage:
                    result[path + ".class"] = jar.read(path + ".class")
            return result
        if target["levelStage"] == "pass":
            return {n: jar.read(n) for n in (fml.FORGE_PASS, f"{halo.PACKAGE}/mixin/BeaconPassMixin.class")}
        # Keep only the Java injectors under test, excluding the Kotlin entry.
        config = json.loads(jar.read(fml.MIXINS))
        keep = (["LevelRendererMixin", "RenderSetupMixin"] if target["family"] in halo.FML_MODERN
                else ["WorldRendererMixin", "QueuedWorldMixin"])
        if not set(keep).issubset(config["client"]):
            raise ValueError("Missing render injector")
        config["client"] = keep
        classes = [f"{halo.PACKAGE}/mixin/{cls}.class" for cls in config["client"]]
        if fml.bundles_extras(target):
            # Use exactly the verified JarJar dependency, not a replacement from the test host.
            classes.append("META-INF/jarjar/metadata.json")
            classes.extend(n for n in jar.namelist() if n.endswith(".jar"))
        return {fml.FORGE_PASS: json.dumps(config).encode(), **{n: jar.read(n) for n in classes}}


def runtime(folder, instance, cache, target, offline, payload=None):
    """Read only installed profile/libraries, never launcher accounts, saves or user mods."""
    mc = target["minecraft"]
    profile = profile_id(target)
    info = json.loads((instance / "versions" / profile / (profile + ".json")).read_bytes())
    modern = target["family"] in halo.FML_MODERN
    forge = target.get("forgeBootstrap")
    if forge:
        jvm, game = forge_args(info, target)
    elif neo_startup(target):
        jvm, game = modern_args(info, target)
    else:
        jvm, game = bootstrap_args(info, target)
    libs = (instance / "libraries").resolve()
    loom = cache / "fabric-loom"
    vanilla = json.loads((loom / mc / "mojang_minecraft_info.json").read_bytes())
    client = loom / mc / "minecraft-client.jar"
    if vanilla["id"] != mc or digest(client, "sha1") != vanilla["downloads"]["client"]["sha1"]:
        raise ValueError("Wrong Minecraft client")
    with zipfile.ZipFile(client) as jar:
        formats = pack_formats(json.loads(jar.read("version.json"))["pack_version"])
    if target["loader"] == "forge" and formats != target["forgePack"]:
        raise ValueError(f"Wrong Forge pack metadata for {mc}: expected {formats}")
    create_world(folder, world_version(client, mc), version_name=mc if modern else None)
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

    if forge:
        client_jar = next(d["downloads"]["artifact"]["path"] for d in info["libraries"]
                          if d["name"].startswith("net.minecraftforge:forge:") and d["name"].endswith(":client"))
        if libs / client_jar not in cp:
            raise ValueError("Missing ForgeBootstrap game jar")
        if modern:
            import fml_modern
            fml_modern.check_patched(libs / client_jar, "forge-" + mc, target)
        else:
            forge_client.check(libs / client_jar, target)
    neo = target["loader"] == "neoforge"
    extras = []
    staged = {}

    def stage(rel):
        src = (libs / rel).resolve()
        staged[src.relative_to(libs).as_posix()] = src
        return src

    def add(group, name, version, suffix=""):
        extras.append(stage(f"{group}/{name}/{version}/{name}-{version}{suffix}.jar"))

    if merged_client(target):
        add("net/neoforged", "minecraft-client-patched", target["loaderVersion"])
        add("net/neoforged", "neoforge", target["loaderVersion"], "-universal")
    elif not forge:
        # 1.21.9 already uses Client but still looks up the split jars in the Maven layout.
        if not neo_startup(target):
            for item in jvm[jvm.index("-p") + 1].split(":"):
                module = stage(Path(item).relative_to("fml-libraries"))
                # BootstrapLauncher 2 rejects module-path jars repeated on a relocated classpath.
                if neo:
                    cp.remove(module)
        group = "net/neoforged" if neo else "net/minecraftforge"
        version = target["loaderVersion"] if neo else mc + "-" + target["loaderVersion"]
        mapping = game[game.index("--fml.neoFormVersion" if neo else "--fml.mcpVersion") + 1]
        for suffix in ("-client", "-universal"):
            add(group, target["loader"], version, suffix)
        for suffix in ("-srg", "-extra"):
            add("net/minecraft", "client", mc + "-" + mapping, suffix)
        if not neo:
            for name in ("fmlcore", "javafmllanguage", "lowcodelanguage", "mclanguage"):
                add(group, name, version)
    if payload and STAGE_CLASS in payload:
        cp.append(event_runtime(cache))
        if fml.MIXINS in payload:
            cp.extend(fml_render.libraries(cache, ROOT))
    compile_probe(folder, target, extras + cp, formats, payload)
    if defer_world(target):
        quick_play = []
        if target["forgeBootstrap"] == "official":
            jvm.append("-Dhalo.waitForTitle=true")
    else:
        quick_play = ["--quickPlaySingleplayer", "HaloTest"]
    return ["-Xmx2304m", "-XX:ActiveProcessorCount=4", *jvm, "-cp", os.pathsep.join(map(str, cp)),
            info["mainClass"], *game, "--username", "HaloTest", "--version", mc, "--accessToken", "0",
            "--gameDir", str(folder), "--assetsDir", str(assets), "--assetIndex", index,
            "--width", "960", "--height", "540", *quick_play], staged


def defer_world(target):
    """ForgeBootstrap Quick Play can start the integrated server before Forge finishes loading."""
    return bool(target.get("forgeBootstrap"))


def official_view(target):
    if target["adapter"] == "26.2":
        return "gui"
    if target.get("renderHook") in {"pipeline-fog", "queued", "queued-setup"} or target["adapter"] == "26.1":
        return "scaled"
    return "legacy"


def adapt_source(folder, path, old, new, *, count=1):
    source = path.read_text(encoding="utf8")
    if source.count(old) != count:
        raise ValueError(f"Unexpected native probe source: {path}")
    adapted = folder / path.name
    adapted.write_text(source.replace(old, new), encoding="utf8")
    return adapted


def event_driver(folder, driver, target, payload):
    """Pass the loader's real context to the unmodified production subscription."""
    receiver = ("net.neoforged.bus.api.IEventBus" if target["loader"] == "neoforge"
                else "net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext")
    constructor = (f"public Driver({receiver} bus) {{\n"
                   "        io.github.u2894638479.bahalo.BeaconStageKt.registerBeaconStage(bus);")
    # Expose only the required signatures to javac, not the full mod jar.
    api = folder / "event-api"
    (api / STAGE_CLASS).parent.mkdir(parents=True)
    (api / STAGE_CLASS).write_bytes(payload[STAGE_CLASS])
    if fml.MIXINS in payload:
        ticker = fml_render.ticker(target)
        tick_class = f"{halo.PACKAGE}/{ticker}.class"
        (api / tick_class).write_bytes(payload[tick_class])
        constructor += f"\n        renderTick = io.github.u2894638479.bahalo.{ticker}::endClientTick;"
    return adapt_source(folder, driver, "public Driver() {", constructor), api


def compile_probe(folder, target, cp, formats, payload=None):
    """Compile only the probe against the installed client, never a full Halo or KotlinMCUI jar."""
    official = target["loader"] == "neoforge" or target.get("forgeBootstrap") == "official"
    src = (ROOT / "tools/legacy-test/NoCursorMixin.java").read_text(encoding="utf8")
    guard = folder / "NoCursorMixin.java"
    guard.write_text(src.replace("net.minecraft.class_3675", "com.mojang.blaze3d.platform.InputConstants")
                     .replace("class_3675", "InputConstants")
                     .replace("method_15984", "grabOrReleaseMouse" if official else "m_84833_"), encoding="utf8")
    classes = folder / "classes"
    classes.mkdir()
    modern = target["family"] in halo.FML_MODERN
    release = halo_isolated.game_java(target["minecraft"])
    driver = PROBE / target["loader"]
    view = driver / "View.java"
    driver_source = driver / "Driver.java"
    # Keep the tick/menu probe shared across native factory signatures.
    if target["family"] == "forge-modern":
        driver_source = adapt_source(folder, driver_source, "ModList.get().", "ModList.")
    elif target["loader"] == "neoforge" and halo.neo_host(target) == "fml2":
        driver_source = driver / "fml2/Driver.java"
    elif target["loader"] == "neoforge" and target["fmlMajor"] == "3":
        driver_source = adapt_source(folder, driver_source, "createScreen(mod,", "createScreen(mc(),")
    extra = []
    if target["loader"] == "forge":
        extra.append(driver / halo.forge_bus(target) / "Ticks.java")
    render = bool(payload and fml.MIXINS in payload)
    if payload and STAGE_CLASS in payload:
        driver_source, api = event_driver(folder, driver_source, target, payload)
        cp = [api, *cp]
    if payload and not render:
        check = PROBE / "dispatch"
        extra.append(check / "BeaconFrames.java")
        if modern:
            # 26.2 renamed LevelRenderer.renderLevel; GameRenderer still encloses the world frame.
            extra.extend(check / "modern" / n for n in
                         ("FrameMixin.java", "Entry.java", "RenderParam.java", "ClientCacheBeaconsRenderer.java"))
        else:
            frame = check / "FrameMixin.java"
            if STAGE_CLASS in payload:
                extra.append(check / "BeaconHaloRenderer.java")
                if not official:
                    frame = adapt_source(folder, frame, '"renderLevel"', '"m_109599_"', count=2)
            extra.append(frame)
            if target["levelStage"] == "queued":
                extra.extend([check / "queued/ClientCacheBeaconsRenderer.java", check / "queued/FilterCheck.java"])
            else:
                extra.append(check / "BufferedBeaconsKt.java")
    if defer_world(target) and not official:
        # Forge 49 renamed LevelRenderer.hasRenderedAllChunks to hasRenderedAllSections.
        view = adapt_source(folder, view, "m_109825_", "m_294493_")
        extra.append(driver / "StartFromTitle.java")
    if official:
        base = PROBE / "official/OfficialProbe.java"
        if target["loader"] == "neoforge" and halo.neo_host(target) == "fml2":
            base = adapt_source(folder, base, ".openWorld(", ".checkForBackupAndLoad(")
        extra.append(base)
        view = PROBE / "official" / official_view(target) / "View.java"
    cmd = ["javac", "--release", str(release), "-proc:none", "-encoding", "UTF-8",
           "-cp", os.pathsep.join(map(str, cp)), "-d", classes, driver_source, view, *extra,
           PROBE / "Probe.java", guard, ROOT / "src/clientTest/java/test/HaloPixels.java"]
    with (folder / "javac.log").open("wb") as stream:
        compiled = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if compiled.returncode:
        raise ValueError(f"Probe compilation failed ({compiled.returncode}); see {folder / 'javac.log'}")
    if int.from_bytes((classes / "test/Driver.class").read_bytes()[6:8], "big") != release + 44:
        raise ValueError("Wrong probe Java release")
    if not (classes / "test/mixin/NoCursorMixin.class").is_file():
        raise ValueError("Missing cursor guard")
    with zipfile.ZipFile(folder / "mods/halo-probe.jar", "x") as jar:
        neo = target["loader"] == "neoforge"
        if not neo or not modern:
            # Forge treats a mod without valid pack metadata as a loading warning.
            jar.writestr("pack.mcmeta", json.dumps({"pack": {"description": "Halo test", **formats}}))
        for p in classes.rglob("*.class"):
            jar.write(p, p.relative_to(classes))
        toml = ('modLoader="javafml"\nloaderVersion="[' + target["fmlMajor"] + ',)"\nlicense="MIT"\n'
                '[[mods]]\nmodId="halotest"\nversion="1.0.0"\ndisplayName="Halo test"\n')
        configs = ["halotest.mixins.json"]
        if payload:
            configs.extend(n for n in (fml.MIXINS, fml.FORGE_PASS) if n in payload)
            for name, data in payload.items():
                jar.writestr(name, data)
        if neo:
            toml += "".join(f'[[mixins]]\nconfig="{name}"\n' for name in configs)
        else:
            jar.writestr("META-INF/MANIFEST.MF",
                         f"Manifest-Version: 1.0\r\nMixinConfigs: {','.join(configs)}\r\n\r\n")
        jar.writestr(fml.descriptor_path(target), toml)
        jar.writestr("halotest.mixins.json", json.dumps({"required": True, "minVersion": "0.8",
                     "package": "test.mixin", "compatibilityLevel": "JAVA_17",
                     "client": ["NoCursorMixin", "FrameMixin"] if payload and not render else ["NoCursorMixin"]}))


def verify_result(folder, mode, code, pack=None):
    log = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    full = mode in ("full", "edit")
    review = mode == "shader" and "FMLPROBE REVIEW shader" in log
    required = [halo_isolated.MARKER, "OpenAL initialized on device No Output", "HALOTEST CURSOR suppressed",
                "FMLPROBE GuiEntry count=1", "FMLPROBE nativeMenu=" + str(full).lower(),
                "FMLPROBE saved/reloaded HUD restored", "FMLPROBE REVIEW shader" if review else "FMLPROBE PASS " + mode]
    if mode in ("iris-off", "shader"):
        if bool(pack) != (mode == "shader"):
            raise ValueError("Missing or unexpected shader pack")
        for name in ("beacon", "player"):
            required.append(f"FMLPROBE graphics={name}.png shaders={str(bool(pack)).lower()} pack={pack or ''}")
    if mode == "edit":
        required += ["FMLPROBE list opened Halo", "FMLPROBE preview and edit persisted clientCache=false"]
    if mode == "direct":
        required.append("FMLPROBE initialCache=false")
    if code or "FMLPROBE FAIL" in log or not all(token in log for token in required):
        raise ValueError(f"Native client failed ({code}); see {folder / 'run.log'}")
    shots = folder / "screenshots"
    images = ["beacon.png", "player.png"]
    if mode == "edit":
        images += ["entries.png", "before.png", "edited.png", "preview.png"]
    if not all((shots / name).is_file() for name in images) or (shots / "ui.png").is_file() != full:
        raise ValueError("Missing or unexpected native screenshot")
    # The fixture deliberately specifies four default values. Serialization may omit
    # those, but must not drop a ring or reset any of the non-default settings.
    saved = json.loads((folder / "config" / CONFIG).read_bytes())
    saved["special"].setdefault("clientCache", True)
    saved["special"].setdefault("enablePlayerHalos", True)
    saved["levels"]["1"][0]["sampler"].setdefault("height", 1)
    saved["players"]["HaloTest"][0]["style"].setdefault("maxAlpha", 1)
    expected = json.loads((ROOT / "src/clientTest/config" / CONFIG).read_bytes())
    if mode in ("direct", "edit"):
        expected["special"]["clientCache"] = False
    if saved != expected:
        raise ValueError("Native config round trip changed the test fixture")
    return "REVIEW" if review else "PASS"


def isolated_options(p):
    p.add_argument("--cache", type=Path, default=Path.home() / ".gradle/caches")
    p.add_argument("--linux-root", default="/")
    p.add_argument("--wsl-distro", default="Ubuntu")
    p.add_argument("--offline", action="store_true")


def preflight(folder, args, target, *, render=None):
    if (args.mode != "preflight" or not preflight_supported(target) or args.mod or args.pack
            or args.candidate or args.sha or (args.check_pass and not supports_pass_check(target))):
        raise ValueError("Expected an isolated preflight without Halo, candidate or other mods")
    print(folder, flush=True)
    (folder / "mods").mkdir(parents=True)
    (folder / "config").mkdir()
    source = None
    if render is not None:
        if render not in fml_render.MODES or args.check_pass:
            raise ValueError("Render and dispatch probes must run separately")
        payload, source = fml_render.load(ROOT, target)
    else:
        payload = pass_payload(target) if args.check_pass else None
    code = launch(folder, args, target, None, payload, render=render)
    java = halo_isolated.game_java(target["minecraft"])
    verify_preflight(folder, code, java, payload, after_title=defer_world(target), render=render)
    check = f"render components ({render})" if render else ("beacon dispatch" if payload else "vanilla scene")
    print("PREFLIGHT", args.target, f"Java {java} isolated {check}; no full mod or UI")
    return source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    targets = halo.check(ROOT)
    p.add_argument("target", choices=[n for n, t in targets.items() if t["family"] in halo.FML])
    p.add_argument("--candidate", type=Path, help="verified candidate directory, never fallback to local jars")
    p.add_argument("--sha", help="full commit SHA required with --candidate")
    p.add_argument("mode", choices=[*sorted(fml.MODES), "preflight"])
    p.add_argument("--instance", type=Path, required=True, help="trusted installed client with versions/ and libraries/")
    p.add_argument("--mod", action="append", type=Path, default=[], help="UI bundle or runtime jar (repeatable)")
    isolated_options(p)
    p.add_argument("--check-pass", action="store_true",
                   help="preflight only: verify the local event subscription or mixin without drawing Halo")
    p.add_argument("--pack", type=Path, help="shader zip for shader mode only")
    args = p.parse_args()
    if bool(args.pack) != (args.mode == "shader"):
        p.error("use --pack exactly in shader mode")
    target = targets[args.target]
    if args.check_pass and (args.mode != "preflight" or not supports_pass_check(target)):
        p.error("--check-pass needs a native dispatch preflight")
    if args.mode == "preflight":
        if not preflight_supported(target) or args.mod or args.candidate or args.sha:
            p.error("preflight needs a native loader without Halo, candidate or other mods")
        folder = WORK / "preflight" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + args.target)
        preflight(folder, args, target)
        return
    if not args.mod:
        p.error("Halo tests require explicit native dependencies via --mod")
    import halo_status
    entry = halo_status.binaries(ROOT, {args.target: target}, args.candidate, args.sha).get(args.target)
    if not entry or entry["binary"] != "PASS":
        p.error(f"absent or invalid target {args.target}: {entry}")
    binary = (args.candidate or ROOT / "build/targets" / args.target / "libs") / entry["jar"]
    folder = WORK / "fml" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + args.target + "-" + args.mode)
    print(folder, flush=True)
    (folder / "mods").mkdir(parents=True)
    (folder / "config").mkdir()
    result = record(folder, target, binary, args.mode, args.mod, args.pack,
                    lambda: launch(folder, args, target, binary), expected=entry["sha256"])
    print(result, args.target, args.mode, digest(folder / "mods" / binary.name))
    if result != "PASS":
        raise SystemExit(1)


def preflight_supported(target):
    return target["family"] in halo.FML


def verify_preflight(folder, code, java, payload=None, *, after_title=False, render=None):
    log = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    required = (halo_isolated.MARKER, "OpenAL initialized on device No Output", "HALOTEST CURSOR suppressed",
                f"FMLPROBE Java {java} world", "FMLPROBE PREFLIGHT world and cameras ready")
    markers = ["FMLPROBE fixture sections refreshed", "FMLPROBE fixture ready"]
    if any(log.count(s) != 1 for s in markers) or log.index(markers[0]) > log.index(markers[1]):
        raise ValueError(f"Expected one settled fixture before capture; see {folder / 'run.log'}")
    if after_title and log.count("FMLPROBE loading fixture after title") != 1:
        raise ValueError(f"Expected one launch after title; see {folder / 'run.log'}")
    pixels = "FMLPROBE component pixels "
    if render is not None:
        if (render not in fml_render.MODES or not payload or fml.MIXINS not in payload
                or log.count(pixels) != 1 or pixels + render not in log):
            raise ValueError(f"Missing or mismatched render component check; see {folder / 'run.log'}")
    elif pixels in log or (payload and fml.MIXINS in payload):
        raise ValueError("Unexpected render components in loader or dispatch preflight")
    elif payload:
        required += ("FMLPROBE one beacon callback per frame",)
        if STAGE_CLASS in payload:
            required += ("FMLPROBE event beacon renderer constructed",)
        if f"{halo.PACKAGE}/mixin/RenderSetupMixin.class" in payload:
            required += ("FMLPROBE render setup textures available",)
        if f"{halo.PACKAGE}/mixin/WorldRendererMixin.class" in payload:
            required += ("FMLPROBE section filter installed once",)
    if payload:
        with zipfile.ZipFile(folder / "mods/halo-probe.jar") as probe:
            if render:
                classes = {n for n in probe.namelist() if n.startswith(halo.PACKAGE + "/")}
                if (classes != {n for n in payload if n.startswith(halo.PACKAGE + "/")}
                        or halo.UI_MARKER in probe.namelist()):
                    raise ValueError("Unexpected classes or UI entry in component preflight")
            if any(probe.read(n) != body for n, body in payload.items()):
                raise ValueError("Probe did not use the verified beacon dispatch or render code")
    if (code or "FMLPROBE FAIL" in log or "FMLPROBE PASS" in log or not all(m in log for m in required)
            or {f.name for f in (folder / "mods").iterdir()} != {"halo-probe.jar"}
            or not all((folder / "screenshots" / f).is_file() for f in ("beacon.png", "player.png"))):
        raise ValueError(f"Java {java} client preflight failed ({code}); see {folder / 'run.log'}")


def record(folder, target, binary, mode, mods, pack, run, *, expected=None, standalone=True):
    """Keep failed attempts in the same history as successful ones."""
    name = target["loader"] + "-" + target["minecraft"]
    data = dict(target=name, scope="fml", runtime="isolated", minecraft=target["minecraft"],
                loader=target["loader"] + " " + target["loaderVersion"], mode=mode, profile=fml.MODES[mode],
                jar=binary.name, sha256=digest(binary), mods=sorted(m.name for m in mods),
                shader=pack.name if pack else None)
    if expected and data["sha256"] != expected:
        raise ValueError("Halo jar changed after verification")
    try:
        code = run()
        data["result"] = verify_result(folder, mode, code, data["shader"])
        data["proof"] = fml.proof(folder, mode, data["shader"])
        if data["proof"]["mods/" + binary.name] != data["sha256"]:
            raise ValueError("Halo jar changed during launch")
        if pack:
            data["shader_sha256"] = data["proof"]["shaderpacks/" + pack.name]
        data["reason"] = {
            "full": "原生配置页、保存和 HUD 恢复",
            "edit": "原生配置页、KotlinMCUI 列表、编辑缓存开关、预览、保存和重新打开",
            "headless": "Headless 渲染，无原生配置按钮",
            "direct": "关闭客户端缓存启动，检查直绘",
            "iris-off": "光影模组已加载，确认光影关闭",
            "shader": "两次截图时都确认指定光影包启用",
        }[mode]
        if data["result"] == "REVIEW":
            data["reason"] += "；光环像素未达阈值，请复核原图"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, zipfile.BadZipFile) as e:
        data.update(result="FAIL" if (folder / "run.log").is_file() else "BLOCKED", reason=str(e))
        raise
    finally:
        (folder / "case.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
        if standalone:
            root = folder.parent
            (root / "report.html").write_text(halo_report.render(root, halo_report.collect(root)), encoding="utf8")
    return data["result"]


def launch(folder, args, target, binary, payload=None, *, render=None):
    if (render is not None) != bool(payload and fml.MIXINS in payload) or (render and render not in fml_render.MODES):
        raise ValueError("Invalid render component preflight")
    if payload and args.mode != "preflight":
        raise ValueError("Render instrumentation is only allowed in preflight")
    if args.mode == "preflight":
        if binary is not None or args.mod or not preflight_supported(target):
            raise ValueError("Preflight may only load the private probe")
    for mod in ([] if args.mode == "preflight" else [binary, *args.mod]):
        dest = folder / "mods" / mod.name
        if dest.exists() or mod.suffix != ".jar" or mod.name == "halo-probe.jar":
            raise ValueError("Unexpected or duplicate mod: " + mod.name)
        shutil.copyfile(mod, dest)
    if args.mode != "preflight" or render:
        fixture = json.loads((ROOT / "src/clientTest/config" / CONFIG).read_bytes())
        if args.mode == "direct" or render == "direct":
            fixture["special"]["clientCache"] = False
        (folder / "config" / CONFIG).write_text(json.dumps(fixture), encoding="utf8")
    (folder / "options.txt").write_text(
        "renderDistance:5\nsimulationDistance:5\nmaxFps:60\npauseOnLostFocus:false\nenableVsync:false\n"
        "tutorialStep:none\nonboardAccessibility:false\nguiScale:2\nfullscreen:false\n"
        "soundCategory_master:0.0\nsoundCategory_music:0.0\n", encoding="ascii")
    if args.mode in ("iris-off", "shader"):
        configure_shader(folder, args.pack)
        if target["loader"] == "forge":
            shutil.copyfile(folder / "config/iris.properties", folder / "config/oculus.properties")
    opts, staged = runtime(folder, args.instance, args.cache, target, args.offline, payload)
    if args.pack:
        opts.insert(0, "-Dhalo.pack=" + args.pack.name)
    if render:
        opts.insert(0, "-Dhalo.renderProbe=" + render)
    elif payload and target["levelStage"] == "queued":
        # Only the target class, only in the private temporary Linux workdir.
        opts[:0] = ["-Dmixin.debug.export=true", "-Dmixin.debug.export.decompile=false",
                    "-Dmixin.debug.export.filter=net.minecraft.client.renderer.LevelRenderer"]
    opts.insert(0, "-Dhalo.mode=" + args.mode)
    isolated = halo_isolated.Settings(args.wsl_distro, args.linux_root, args.offline)
    return halo_isolated.launch(folder, opts, isolated, 360, fml=staged)


if __name__ == "__main__":
    main()
