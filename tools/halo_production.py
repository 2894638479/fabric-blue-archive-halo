"""Isolated Fabric 26.x production-path rendering checks (Windows x64, JDK 25)."""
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

import halo_report
import release

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/production-test"


def digest(path, algorithm="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algorithm).hexdigest()


def classpath(cache, loader, mc, launcher_libraries=None):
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
    for scope in ("common", "client"):
        for dep in installer["libraries"].get(scope, []):
            cp.append(library(*dep["name"].split(":"), sha1=dep.get("sha1")))
    loom = cache / "fabric-loom"
    info = json.loads((loom / mc / "mojang_minecraft_info.json").read_text(encoding="utf8"))
    for dep in info["libraries"]:
        rules = dep.get("rules", [])
        if rules and not any(rule.get("os", {}).get("name") == "windows"
                             and rule["action"] == "allow" for rule in rules):
            continue
        artifact = dep["downloads"]["artifact"]
        cp.append(library(*dep["name"].split(":")[:3], Path(artifact["path"]).name,
                          artifact["sha1"], artifact["path"]))
    client = loom / mc / "minecraft-client.jar"
    if info["id"] != mc or digest(client, "sha1") != info["downloads"]["client"]["sha1"]:
        raise ValueError("Wrong Minecraft client")
    assets = loom / "assets"
    index = mc + "-" + info["assetIndex"]["id"]
    if not (assets / "indexes" / (index + ".json")).is_file():
        raise ValueError(f"Missing assets for {mc}: run downloadAssets for this target first")
    return cp + [client], assets, index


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


def judge(folder, code, profile, sha):
    text = (folder / "run.log").read_text(encoding="utf8", errors="replace")
    if code != 0:
        return "FAIL", f"游戏退出码 {code}，见日志"
    marker = f"HALOTEST ENV profile={profile} sha256={sha} shaders={str(profile == 'shader').lower()}"
    if marker not in text:
        return "FAIL", "未证实正式加载路径、候选包哈希或光影状态"
    for name in ("beacon", "player"):
        paths = list((folder / "screenshots").glob(f"*_{name}.png"))
        if len(paths) != 1 or not paths[0].is_file() or not paths[0].stat().st_size:
            return "FAIL", f"截图缺失或不唯一：{name}"
    if "HALOTEST REVIEW" in text:
        return "REVIEW", "光影已启用，颜色阈值未通过，请对照截图人工判断"
    if "HALOTEST PASS" not in text:
        return "FAIL", "缺少测试完成标记"
    return "PASS", "加载来源、光影状态及第一/第三人称颜色覆盖检查通过"


def launch(folder, runtime, mc, profile, sha):
    cp, assets, index = runtime
    args = [
        "-Xmx3G", "-XX:ActiveProcessorCount=5", "--enable-native-access=ALL-UNNAMED",
        "--sun-misc-unsafe-memory-access=allow", "-Dfabric.development=false",
        "-Dfabric.client.gametest=true", "-Dfabric.client.gametest.modid=halotest",
        "-Dfabric.client.gametest.testModResourcesPath=" + str(folder / "testresources"),
        "-Dhalo.profile=" + profile, "-Dhalo.sha256=" + sha,
        "-cp", os.pathsep.join(map(str, cp)), "net.fabricmc.loader.impl.launch.knot.KnotClient",
        "--username", "HaloTest", "--version", mc, "--accessToken", "0",
        "--gameDir", str(folder), "--assetsDir", str(assets), "--assetIndex", index,
        "--width", "960", "--height", "540",
    ]
    (folder / "testresources").mkdir()
    (folder / "launch.args").write_text(
        "".join('"' + arg.replace("\\", "/") + '"\n' for arg in args), encoding="utf8")
    with (folder / "run.log").open("wb") as log:
        # Sodium's Windows/NVIDIA workaround needs more command line space than "java @launch.args".
        proc = subprocess.run(["java", "@" + str(folder.resolve() / "launch.args")], cwd=folder,
                              stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW, timeout=600)
    return judge(folder, proc.returncode, profile, sha)


def run_case(folder, profile, pack, mc, mods, binary, sha, runtime, deps):
    folder.mkdir()
    case = {"profile": profile, "minecraft": mc, "jar": binary.name, "sha256": sha,
            "shader": pack.name if pack else None, "mods": []}
    try:
        selected = mods + [binary]
        shutil.copytree(ROOT / "src/clientTest/config", folder / "config")
        if profile != "vanilla":
            configure_shader(folder, pack)
        if pack:
            case["shader_sha256"] = digest(folder / "shaderpacks" / pack.name)
        if profile != "vanilla":
            selected += graphics_mods(deps)
        (folder / "mods").mkdir()
        for path in selected:
            shutil.copyfile(path, folder / "mods" / path.name)
            case["mods"].append(path.name)
        case["result"], case["reason"] = launch(folder, runtime, mc, profile, sha)
    except FileNotFoundError as exc:
        case.update(result="BLOCKED", reason=str(exc))
    except (OSError, ValueError, subprocess.TimeoutExpired, KeyError, zipfile.BadZipFile) as exc:
        case.update(result="FAIL", reason=str(exc))
    (folder / "case.json").write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf8")
    print(folder.name, case["result"], case["reason"], flush=True)
    return case["result"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="unpacked release candidate")
    parser.add_argument("--sha", required=True, help="expected full commit SHA of the candidate")
    parser.add_argument("--target", default="fabric-26.2")
    parser.add_argument("--deps", type=Path, default=WORK / "deps", help="trusted local Iris and Sodium jars")
    parser.add_argument("--iris-off", action="store_true", help="also run Iris with shaders disabled")
    parser.add_argument("--pack", type=Path, action="append", default=[], help="shader zip; repeatable, implies --iris-off")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("currently supports Windows x64 only")
    receipt = json.loads((args.candidate / "release.json").read_text(encoding="utf8"))
    release.verify(receipt["version"], args.sha, args.candidate)
    if args.target not in receipt["targets"]:
        parser.error("target absent from verified candidate")
    _, configs = release.manifest(receipt["version"])
    config = configs[args.target]
    name = release.artifact_name(receipt["version"], config)
    sha = receipt["files"][name]["sha256"]
    tests = ROOT / "build/targets" / args.target / "halo-client-test"
    prepared = json.loads((tests / "production.json").read_text(encoding="utf8"))
    mc = config["minecraft"]
    if prepared["minecraft"] != mc:
        parser.error("wrong target: rerun prepareHaloProduction")
    jars = prepared["jars"]
    mods = [Path(jars[n]) for n in ("fabric-api", "fabric-language-kotlin", "fabric-client-gametest-api-v1")]
    mods.append(tests / "halo-client-test.jar")
    runtime = classpath(Path(prepared["cache"]), Path(jars["fabric-loader"]), mc)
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
                                args.candidate / name, sha, runtime, args.deps))
        (batch / "report.html").write_text(halo_report.render(batch, halo_report.collect(batch)), encoding="utf8")
    if "FAIL" in results or "BLOCKED" in results:
        return 1
    return 2 if "REVIEW" in results else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        sys.exit(f"Production inputs invalid: {exc}")
