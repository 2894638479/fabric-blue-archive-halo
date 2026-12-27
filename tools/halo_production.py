"""Isolated Fabric 26.x production-path rendering checks (JDK 25)."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import halo
import halo_report
import halo_isolated
import release

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/production-test"


def digest(path, algorithm="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def driver_inputs(root, adapter):
    """Match the Java sources and resources in gradle/halo-client-test.gradle."""
    sources = [root / "gradle/halo-client-test.gradle"]
    for tree in (root / "src/clientTest", root / "src/adapters" / adapter / "clientTest"):
        sources.extend((tree / "java").rglob("*.java"))
    sources.extend((root / "src/clientTest/resources").rglob("*"))
    return {p.relative_to(root).as_posix(): digest(p) for p in sources if p.is_file()}


def load_driver(folder, target, props, *, root=ROOT):
    """Validate both the cached test code and the pinned runtime before launching Java."""
    rebuild = "rerun prepareHaloProduction or verify without --prepared"
    jar = folder / "halo-client-test.jar"
    try:
        data = json.loads((folder / "production.json").read_bytes(), object_pairs_hook=halo.unique)
        if data["minecraft"] != target["minecraft"]:
            raise ValueError("wrong driver target")
        if "driver" not in data:
            raise ValueError("missing driver fingerprint")
        driver = data["driver"]
        if driver["inputs"] != driver_inputs(root, target["adapter"]):
            raise ValueError("outdated driver sources or resources")
        if driver["sha256"] != digest(jar):
            raise ValueError("driver jar hash mismatch")
        required = {"test/HaloTest.class", "test/HaloUiTest.class", "test/HaloPixels.class",
                    "test/HaloCapture.class", "test/HaloGraphics.class", "test/mixin/NoCursorMixin.class"}
        with zipfile.ZipFile(jar) as archive:
            if not required.issubset(archive.namelist()):
                raise ValueError("incomplete driver jar")
        jars = {mod: Path(data["jars"][mod]) for mod in (
            "fabric-api", "fabric-loader", "fabric-language-kotlin", "fabric-client-gametest-api-v1")}
        for mod, version in [("fabric-api", target["fabricApi"]), ("fabric-loader", props["loader_version"]),
                             ("fabric-language-kotlin", props["fabric_kotlin_version"])]:
            if jars[mod].name != f"{mod}-{version}.jar":
                raise ValueError(f"outdated {mod}")
        return jar, jars, Path(data["cache"])
    except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile) as exc:
        raise ValueError(f"invalid prepared driver ({exc}); {rebuild}") from exc


def classpath(cache, loader, mc, launcher_libraries=None, *, isolated=None):
    """Match the Fabric installer and Mojang client manifests, not a dev run."""
    def library(group, name, version, filename=None, sha1=None, artifact=None):
        folder = cache / "modules-2/files-2.1" / group / name / version
        matches = list(folder.glob("*/" + (filename or f"{name}-{version}.jar")))
        if launcher_libraries and artifact and sha1:
            matches.append(launcher_libraries / artifact)
        for jar in matches:
            # Gradle stores SHA-1 directory names without leading zeroes.
            if jar.is_file() and digest(jar, "sha1") == (sha1 or jar.parent.name.zfill(40)):
                return jar
        raise ValueError(f"Missing or corrupt cached library: {folder} {filename or ''}")

    with zipfile.ZipFile(loader) as z:
        installer = json.loads(z.read("fabric-installer.json"))
    cp = [loader]
    overrides = set()
    for scope in ("common", "client"):
        for dep in installer["libraries"].get(scope, []):
            group, name, version = dep["name"].split(":")
            cp.append(library(group, name, version, sha1=dep.get("sha1")))
            overrides.add((group, name))
    loom = cache / "fabric-loom"
    info = json.loads((loom / mc / "mojang_minecraft_info.json").read_text(encoding="utf8"))
    for dep in info["libraries"]:
        rules = dep.get("rules", [])
        platform = "linux" if isolated else "windows"
        if rules and not any(rule.get("os", {}).get("name") == platform
                             and rule["action"] == "allow" for rule in rules):
            continue
        # Fabric replaces matching vanilla libraries (e.g. ASM on 1.21.4).
        # Classified artifacts such as native libraries must still be included.
        coords = dep["name"].split(":")
        if len(coords) == 3 and tuple(coords[:2]) in overrides:
            continue
        artifact = dep["downloads"]["artifact"]
        if isolated and rules and "aarch" in dep["name"]:
            continue
        try:
            jar = library(*coords[:3], Path(artifact["path"]).name, artifact["sha1"], artifact["path"])
        except ValueError:
            if not isolated or not rules:
                raise
            jar = halo_isolated.native_library(WORK / "linux-libs", artifact, isolated.offline)
        cp.append(jar)
    client = loom / mc / "minecraft-client.jar"
    if info["id"] != mc or digest(client, "sha1") != info["downloads"]["client"]["sha1"]:
        raise ValueError("Wrong Minecraft client")
    assets = loom / "assets"
    index = mc + "-" + info["assetIndex"]["id"]
    if not (assets / "indexes" / (index + ".json")).is_file():
        raise ValueError(f"Missing assets for {mc}: run downloadAssets for this target first")
    return cp + [client], assets, index


def cached_mod(cache, group, name, version):
    folder = cache / "modules-2/files-2.1" / group / name / version
    matches = list(folder.glob(f"*/{name}-{version}.jar"))
    if not matches:
        raise FileNotFoundError(f"Missing dependency: {name} {version}")
    for jar in matches:
        if digest(jar, "sha1") == jar.parent.name.zfill(40):
            return jar
    raise ValueError(f"Corrupt dependency: {folder}")


def default_modes(target):
    return ["bare", "menu", "full"] if target.get("backend") else ["bare", "menu"]


def ui_mods(cache, target, props, mode, headless=None):
    if target.get("loader") != "fabric":
        raise ValueError("Cannot install a Fabric host on another loader")
    group = "com.github.2894638479"
    if mode == "full":
        if not target.get("backend"):
            raise ValueError("no game backend configured for " + target["minecraft"])
        version = "v" + target["backend"] + "-fabric-" + target["minecraft"]
        host = cached_mod(cache, group, "KotlinMCUI-backend", version)
        bundled = False
    else:
        if not headless or not headless.is_file():
            raise FileNotFoundError("provide the matching Fabric Headless jar with --headless")
        # Both distributions have the same mod id and version. Test the actual
        # nested Core in the published bundle, not a second copy from Gradle.
        sha = digest(headless)
        bundled = sha == props.get("kotlinmcui_headless_bundle_sha256")
        if not bundled and sha != props.get("kotlinmcui_headless_sha256"):
            raise ValueError("expected the pinned Fabric Headless backend or bundle; SHA-256: " + sha)
        host = headless
    jars = [host]
    if not bundled:
        jars.insert(0, cached_mod(cache, group, "KotlinMCUI", "v" + props["kotlinmcui_version"]))
    if mode in ("menu", "full"):
        jars.append(cached_mod(cache, "com.terraformersmc", "modmenu", target["modMenu"]))
    return jars


def graphics_mods(deps):
    result = {}
    for path in deps.glob("*.jar"):
        with zipfile.ZipFile(path) as z:
            if "fabric.mod.json" not in z.namelist():
                continue
            mod_id = json.loads(z.read("fabric.mod.json"))["id"]
        if mod_id in ("iris", "sodium"):
            if mod_id in result:
                raise ValueError(f"Multiple {mod_id} jars in {deps}")
            result[mod_id] = path
    missing = {"iris", "sodium"} - result.keys()
    if missing:
        raise FileNotFoundError(f"Missing {', '.join(sorted(missing))} in {deps}")
    return list(result.values())


def configure_shader(folder, pack):
    if pack:
        if not pack.is_file() or pack.suffix.lower() != ".zip" or not zipfile.is_zipfile(pack):
            raise ValueError(f"Invalid shader pack: {pack}")
        with zipfile.ZipFile(pack) as archive:
            if not any(name.startswith("shaders/") for name in archive.namelist()):
                raise ValueError(f"No shaders/ entry in {pack}")
        (folder / "shaderpacks").mkdir()
        shutil.copyfile(pack, folder / "shaderpacks" / pack.name)
    props = "enableShaders=" + ("true" if pack else "false") + "\n"
    if pack:
        props += f"shaderPack={pack.name}\n"
    (folder / "config/iris.properties").write_text(props, encoding="utf8")


def verify_graphics(log, prefix, names, profile, pack):
    """Require the requested state and exact pack once per capture, in order."""
    active = profile == "shader"
    if bool(pack) != active:
        raise ValueError("Missing or unexpected shader pack")
    actual = [line.split(prefix, 1)[1] for line in log.splitlines() if prefix in line]
    expected = [f"{name} shaders={str(active).lower()} pack={pack or ''}" for name in names]
    if actual != expected:
        raise ValueError(f"Unverified Iris state: expected {expected}, found {actual[:4]}")


def judge(folder, code, profile, sha, pack=None):
    text = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    if code != 0:
        return "FAIL", f"游戏退出码 {code}，见日志"
    marker = f"HALOTEST ENV profile={profile} sha256={sha} shaders={str(profile == 'shader').lower()}"
    if marker not in text:
        return "FAIL", "未证实正式加载路径、候选包哈希或光影状态"
    if profile in ("shader", "iris-off"):
        try:
            verify_graphics(text, "HALOTEST GRAPHICS ", ("0000_beacon", "0001_player"), profile, pack)
        except ValueError as exc:
            return "FAIL", str(exc)
    for name in ("beacon", "player"):
        paths = list((folder / "screenshots").glob(f"*_{name}.png"))
        if len(paths) != 1 or not paths[0].is_file() or not paths[0].stat().st_size:
            return "FAIL", f"截图缺失或不唯一：{name}"
    if "HALOTEST REVIEW" in text:
        return "REVIEW", "光影已启用，颜色阈值未通过，请对照截图人工判断"
    if "HALOTEST PASS" not in text:
        return "FAIL", "缺少测试完成标记"
    return "PASS", "加载来源、光影状态及第一/第三人称颜色覆盖检查通过"


def quiet_client(folder, driver):
    """Refuse stale test jars before starting Java. Only change the disposable instance."""
    with zipfile.ZipFile(folder / "mods" / driver) as jar:
        meta = json.loads(jar.read("fabric.mod.json"))
        config = "halotest.mixins.json"
        if (meta.get("id") != "halotest" or config not in meta.get("mixins", [])
                or config not in jar.namelist() or "test/mixin/NoCursorMixin.class" not in jar.namelist()):
            raise ValueError("missing cursor guard; rebuild the test mod without --prepared")
        guard = json.loads(jar.read(config))
        if (guard.get("required") is not True or guard.get("package") != "test.mixin"
                or "NoCursorMixin" not in guard.get("client", [])):
            raise ValueError("invalid cursor guard configuration")
    options = folder / "options.txt"
    lines = options.read_text(encoding="utf8").splitlines() if options.exists() else []
    overrides = {"fullscreen": "false", "soundCategory_master": "0.0", "soundCategory_music": "0.0"}
    lines = [line for line in lines if line.partition(":")[0] not in overrides]
    lines.extend(f"{key}:{value}" for key, value in overrides.items())
    options.write_text("\n".join(lines) + "\n", encoding="utf8")
    # A separate Win32 desktop shares the user's audio endpoints. Use OpenAL Soft's null backend.
    return {**os.environ, "ALSOFT_DRIVERS": "null"}


def launch(folder, runtime, mc, profile, sha, *, ui_binary=None, isolated=None, pack=None):
    environment = quiet_client(folder, "halo-client-test.jar")
    cp, assets, index = runtime
    args = [
        "-Xmx3G", "-XX:ActiveProcessorCount=5", "--enable-native-access=ALL-UNNAMED",
        "--sun-misc-unsafe-memory-access=allow", "-Dfabric.development=false",
    ]
    if pack:
        args.append("-Dhalo.pack=" + pack)
    if ui_binary:
        args += ["-Dhalo.ui=" + profile, "-Dhalo.jar=" + str(ui_binary)]
    else:
        (folder / "testresources").mkdir()
        args += [
            "-Dfabric.client.gametest=true", "-Dfabric.client.gametest.modid=halotest",
            "-Dfabric.client.gametest.testModResourcesPath=" + str(folder / "testresources"),
            "-Dhalo.profile=" + profile, "-Dhalo.sha256=" + sha,
        ]
    args += [
        "-cp", os.pathsep.join(map(str, cp)), "net.fabricmc.loader.impl.launch.knot.KnotClient",
        "--username", "HaloTest", "--version", mc, "--accessToken", "0",
        "--gameDir", str(folder), "--assetsDir", str(assets), "--assetIndex", index,
        "--width", "960", "--height", "540",
    ]
    code = run_client(folder, args, "java", environment, 600, isolated)
    if ui_binary:
        return judge_ui(folder, code, profile)
    return judge(folder, code, profile, sha, pack)


def run_client(folder, args, java, environment, timeout, isolated):
    if isolated is not None:
        return halo_isolated.launch(folder, args, isolated, timeout)
    argfile = folder.resolve() / "launch.args"
    argfile.write_text("".join('"' + arg.replace("\\", "/") + '"\n' for arg in args), encoding="utf8")
    with (folder / "run.log").open("wb") as log:
        return subprocess.run([java, "@" + str(argfile)], cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW, env=environment, timeout=timeout).returncode


def judge_ui(folder, code, mode):
    text = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    for line in text.splitlines():
        if "HALOUI FAIL " in line:
            return "FAIL", line.partition("HALOUI FAIL ")[2]
    if "Mod blue-archive-halo provides a broken implementation of ModMenuApi" in text:
        return "FAIL", "Mod Menu 拒绝了 Halo 的配置入口"
    if code != 0 or f"HALOUI PASS {mode}" not in text or "load config failed" in text:
        return "FAIL", f"配置入口验证失败（退出码 {code}），见日志"
    expected = "true" if mode == "full" else "false"
    if f"HALOUI AVAILABLE {expected}" not in text:
        return "FAIL", "缺少正确的 Mod Menu 按钮状态，请重新准备测试驱动"
    if mode == "menu":
        if "HALOUI FACTORY null" not in text:
            return "FAIL", "未证实 Mod Menu 入口不可用"
        return "PASS", "Headless 下 Mod Menu 未创建游戏配置页"
    shot = folder / "screenshots/ui.png"
    if ("HALOUI OPEN hudHidden=true configUnchanged=true" not in text
            or not any("HALOUI CLOSED hudHidden=" in line and "saved=true" in line for line in text.splitlines())
            or not shot.is_file() or not shot.stat().st_size):
        return "FAIL", "缺少配置页截图、保存时机或 HUD 恢复证据"
    return "PASS", "配置页打开期间隐藏 HUD、未提前写盘，关闭后保存并恢复 HUD"


def run_case(folder, profile, pack, mc, mods, binary, sha, runtime, deps, *, isolated=None):
    folder.mkdir()
    case = {"profile": profile, "minecraft": mc, "jar": binary.name, "sha256": sha,
            "shader": pack.name if pack else None, "mods": []}
    case["runtime"] = "isolated" if isolated else "windows"
    ui = profile in ("full", "menu")
    if ui:
        case["scope"] = "ui"
    try:
        selected = mods + [binary]
        shutil.copytree(ROOT / "src/clientTest/config", folder / "config")
        if ui:
            # A fresh normal client otherwise stops at accessibility onboarding, not the title screen.
            (folder / "options.txt").write_text(
                "onboardAccessibility:false\npauseOnLostFocus:false\nguiScale:2\nmaxFps:60\n", encoding="ascii")
        if profile in ("iris-off", "shader"):
            configure_shader(folder, pack)
            if pack:
                case["shader_sha256"] = digest(folder / "shaderpacks" / pack.name)
            selected += graphics_mods(deps)
        (folder / "mods").mkdir()
        for path in selected:
            shutil.copyfile(path, folder / "mods" / path.name)
            case["mods"].append(path.name)
        copied = folder / "mods" / binary.name
        if digest(copied) != sha:
            raise ValueError("Binary changed during verification")
        case["result"], case["reason"] = launch(folder, runtime, mc, profile, sha,
                                               ui_binary=copied if ui else None, isolated=isolated,
                                               pack=case["shader"])
    except FileNotFoundError as exc:
        case.update(result="FAIL" if (folder / "run.log").exists() else "BLOCKED", reason=str(exc))
    except (OSError, ValueError, subprocess.TimeoutExpired, KeyError, zipfile.BadZipFile) as exc:
        case.update(result="FAIL", reason=str(exc))
    (folder / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf8")
    print(folder.name, case["result"], case["reason"], flush=True)
    return case["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="unpacked release candidate")
    parser.add_argument("--sha", required=True, help="expected full commit SHA of the candidate")
    parser.add_argument("--headless", type=Path, required=True, help="matching Fabric Headless backend or bundle jar")
    parser.add_argument("--target", default="fabric-26.2")
    parser.add_argument("--deps", type=Path, default=WORK / "deps", help="trusted local Iris and Sodium jars")
    parser.add_argument("--iris-off", action="store_true", help="also run Iris with shaders disabled")
    parser.add_argument("--pack", type=Path, action="append", default=[], help="shader zip; repeatable, implies --iris-off")
    halo_isolated.configure(parser)
    args = parser.parse_args()
    halo_isolated.validate(args)
    isolated = halo_isolated.settings(args)
    receipt = json.loads((args.candidate / "release.json").read_text(encoding="utf8"))
    release.verify(receipt["version"], args.sha, args.candidate)
    if args.target not in receipt["targets"]:
        parser.error("target absent from verified candidate")
    _, configs = release.manifest(receipt["version"])
    config = configs[args.target]
    if config["family"] != "fabric-modern":
        parser.error("legacy candidates require tools/halo.py verify " + args.target + " --candidate DIR --sha SHA")
    name = release.artifact_name(receipt["version"], config)
    sha = receipt["files"][name]["sha256"]
    tests = ROOT / "build/targets" / args.target / "halo-client-test"
    props = halo.properties(ROOT / "gradle.properties")
    driver, jars, cache = load_driver(tests, config, props)
    mc = config["minecraft"]
    mods = [jars[n] for n in ("fabric-api", "fabric-language-kotlin", "fabric-client-gametest-api-v1")]
    mods.append(driver)
    mods.extend(ui_mods(cache, config, props, "bare", args.headless))
    runtime = classpath(cache, jars["fabric-loader"], mc, isolated=isolated)
    cases = [("vanilla", None)]
    if args.iris_off or args.pack:
        cases.append(("iris-off", None))
    cases.extend(("shader", pack) for pack in args.pack)

    batch = WORK / args.target / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    batch.mkdir(parents=True)
    print(batch, flush=True)
    results = []
    for i, (profile, pack) in enumerate(cases, 1):
        results.append(run_case(batch / f"{i:02d}-{profile}", profile, pack, mc, mods,
                                args.candidate / name, sha, runtime, args.deps, isolated=isolated))
        (batch / "report.html").write_text(halo_report.render(batch, halo_report.collect(batch)), encoding="utf8")
    if "FAIL" in results or "BLOCKED" in results:
        return 1
    return 2 if "REVIEW" in results else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        sys.exit(f"Production inputs invalid: {exc}")
