"""Run installed-jar smoke checks with one isolated instance per target/profile."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import zipfile

import halo
import halo_production as prod
import halo_report
import halo_isolated
import legacy_production as legacy
import release
import native_matrix


def configure(parser):
    halo.selection(parser)
    parser.add_argument("--mode", choices=["bare", "direct", "menu", "full"], action="append",
                        help="repeatable; direct (legacy without beacon cache) is opt-in")
    parser.add_argument("--iris-off", action="store_true", help="add an Iris/Sodium control")
    parser.add_argument("--graphics-for", action="append", default=[],
                        help="limit extra graphics cases to these targets (repeatable)")
    parser.add_argument("--baseline", type=Path, help="legacy only: old test config files under <root>/<target>")
    parser.add_argument("--pack", type=Path, action="append", default=[], help="shader zip; adds the Iris control")
    parser.add_argument("--deps", type=Path, default=prod.WORK / "deps", help="trusted Iris/Sodium folder per target")
    parser.add_argument("--libraries", type=Path, help="optional Minecraft launcher libraries, checked by SHA-1")
    parser.add_argument("--headless", type=Path, help="Fabric Headless backend or bundle jar for all profiles except full")
    parser.add_argument("--native", type=Path, help="trusted JSON with per-target native instances and mod sets")
    halo_isolated.configure(parser)
    parser.add_argument("--java17", default="java", help="Windows Java 17 game JVM")
    parser.add_argument("--java21", default="java", help="Windows Java 21 game JVM")
    parser.add_argument("--candidate", type=Path, help="use verified release binaries instead of local builds")
    parser.add_argument("--sha", help="required full commit SHA with --candidate")
    parser.add_argument("--plan", action="store_true", help="show planned cases without starting Java")
    parser.add_argument("--prepared", action="store_true", help="reuse previously prepared 26.x drivers")


def plan(args, targets):
    if bool(args.candidate) != bool(args.sha):
        raise ValueError("--candidate and --sha are required together")
    if args.candidate and args.affected is not None:
        raise ValueError("never narrow candidate checks with --affected")
    native = native_matrix.load(args.native, targets)
    if native and not args.targets and not args.all and args.affected is None:
        names = list(native)
    else:
        names = halo.selected_names(args, targets, default="fabric-26.2")
    unsupported = [n for n in names if targets[n]["family"] == "neoforge-modern"]
    if unsupported:
        message = "No Java 25 NeoForge probe: " + ", ".join(unsupported)
        if args.targets or args.candidate or set(args.graphics_for).intersection(unsupported):
            raise ValueError(message)
        print("SKIP:", message)
        names = [n for n in names if n not in unsupported]
    missing = [n for n in names if targets[n]["family"] in halo.FML and n not in native]
    if missing:
        message = "Fabric client probe cannot test " + ", ".join(missing) + "; supply --native or use tools/fml_smoke.py"
        if args.targets or args.candidate or set(args.graphics_for).intersection(missing):
            raise ValueError(message)
        print("SKIP:", message)
        names = [n for n in names if n not in missing]
    if args.mode and len(set(args.mode)) != len(args.mode):
        raise ValueError("duplicate mode")
    graphics = args.iris_off or bool(args.pack)
    modern = {name for name in names if targets[name]["family"] == "fabric-modern"}
    if args.baseline and (modern or "direct" in (args.mode or [])):
        raise ValueError("--baseline requires legacy targets without direct mode")
    if args.graphics_for and (not graphics or not set(args.graphics_for) <= set(names)):
        raise ValueError("--graphics-for requires selected targets and --iris-off or --pack")
    enabled = set(args.graphics_for) or set(names)
    if len({p.resolve() for p in args.pack}) != len(args.pack):
        raise ValueError("duplicate shader pack")
    result = {}
    for name in names:
        t = targets[name]
        if name in native:
            result[name] = native_matrix.plan(args, name, native[name], graphics and name in enabled)
            continue
        modes = args.mode or prod.default_modes(t)
        if "direct" in modes and name in modern:
            raise ValueError("direct mode requires legacy targets")
        if "full" in modes and not t.get("backend"):
            raise ValueError(f"{name} has no game backend")
        cases = [(mode, None) for mode in modes]
        if graphics and name in enabled:
            if "bare" not in modes:
                cases.insert(0, ("bare", None))
            cases.append(("iris-off", None))
            cases.extend(("shader", pack) for pack in args.pack)
        result[name] = cases
    return result


def evidence(folder, target, mode, pack, binary, sha, exc):
    folder.mkdir(parents=True, exist_ok=True)
    status = "BLOCKED" if isinstance(exc, FileNotFoundError) and not (folder / "run.log").exists() else "FAIL"
    data = dict(minecraft=target["minecraft"], profile=mode, result=status, reason=str(exc),
                jar=binary.name, sha256=sha, shader=pack.name if pack else None)
    if target["family"] == "fabric-modern" and mode in ("menu", "full"):
        data["scope"] = "ui"
    (folder / "case.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(folder.name, status, exc, flush=True)


def report(batch):
    cases = halo_report.collect(batch, matrix=True)
    (batch / "report.html").write_text(halo_report.render(batch, cases), encoding="utf-8")
    summary = [dict(case["data"], folder=case["name"], result=case["status"]) for case in cases]
    (batch / "results.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def exit_code(results, expected):
    if not expected or len(results) != expected or any(r["result"] not in {"PASS", "REVIEW"} for r in results):
        return 1
    return 2 if any(r["result"] == "REVIEW" for r in results) else 0


def graphics_dir(args, name):
    path = args.deps / name
    if not path.is_dir() and ((not args.all and args.affected is None and len(args.targets) <= 1) or len(set(args.graphics_for)) == 1):
        return args.deps
    return path


def modern(args, name, target, cases, binary, sha, folder):
    if not args.prepared:
        halo.gradle(halo.ROOT, name, target, "prepareHaloProduction", args.offline)
    driver = halo.ROOT / "build/targets" / name / "halo-client-test"
    prepared = json.loads((driver / "production.json").read_text(encoding="utf-8"))
    mc = target["minecraft"]
    test_jar = driver / "halo-client-test.jar"
    with zipfile.ZipFile(test_jar) as archive:
        if any(m in {"menu", "full"} for m, _ in cases) and "test/HaloUiTest.class" not in archive.namelist():
            raise ValueError("outdated UI driver; rerun without --prepared")
    if prepared["minecraft"] != mc:
        raise ValueError("wrong test driver target; rerun without --prepared")
    props = halo.properties(halo.ROOT / "gradle.properties")
    jars = {k: Path(v) for k, v in prepared["jars"].items()}
    cache = Path(prepared["cache"])
    for mod, version in [("fabric-api", target["fabricApi"]), ("fabric-loader", props["loader_version"]),
                         ("fabric-language-kotlin", props["fabric_kotlin_version"])]:
        if jars[mod].name != f"{mod}-{version}.jar":
            raise ValueError(f"outdated {mod}; rerun without --prepared")
    isolated = halo_isolated.settings(args)
    runtime = None
    deps = graphics_dir(args, name)
    folder.mkdir(parents=True)
    for i, (mode, pack) in enumerate(cases, 1):
        leaf = folder / f"{i:02d}-{mode}"
        try:
            mods = [jars["fabric-api"], jars["fabric-language-kotlin"], test_jar]
            mods.extend(prod.ui_mods(cache, target, props, mode, args.headless))
            if runtime is None:
                runtime = prod.classpath(cache, jars["fabric-loader"], mc, args.libraries, isolated=isolated)
            if mode not in ("menu", "full"):
                mods.append(jars["fabric-client-gametest-api-v1"])
            # Keep the existing GameTest profile contract.
            profile = "vanilla" if mode == "bare" else mode
            prod.run_case(leaf, profile, pack, mc, mods, binary, sha, runtime, deps, isolated=isolated)
        except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
            evidence(leaf, target, mode, pack, binary, sha, exc)
        report(folder.parent)


def verify(args, targets):
    candidate = None
    if args.candidate and args.sha:
        candidate = json.loads((args.candidate / "release.json").read_bytes(), object_pairs_hook=halo.unique)
        release.verify(candidate["version"], args.sha, args.candidate)
        if not args.targets and not args.all and args.affected is None:
            args.targets = candidate["targets"]
    jobs = plan(args, targets)
    if candidate and not set(jobs) <= set(candidate["targets"]):
        raise ValueError("requested target absent from verified candidate")
    for name, cases in jobs.items():
        if targets[name]["family"] in halo.FML:
            print(name, ", ".join(case.describe() for case in cases))
        else:
            print(name, ", ".join(mode + (":" + pack.name if pack else "") for mode, pack in cases))
    if not jobs:
        print("No affected targets")
        return 0
    if args.plan:
        return 0
    halo_isolated.validate(args)
    batch = prod.WORK / "matrix" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    batch.mkdir(parents=True)
    print(batch, flush=True)
    run_targets(args, targets, jobs, batch, candidate)
    print(batch / "report.html")
    results = report(batch)
    for result in results:
        if result["result"] != "PASS":
            print(result["folder"], result["result"], result.get("reason", ""))
    return exit_code(results, sum(map(len, jobs.values())))


def run_targets(args, targets, jobs, batch, candidate=None):
    version = halo.properties(halo.ROOT / "gradle.properties")["mod_version"]
    for name, cases in jobs.items():
        target = targets[name]
        folder = batch / name
        filename = release.artifact_name(version, target)
        source = args.candidate if candidate else halo.ROOT / "build/targets" / name / "libs"
        binary = source / filename
        sha = None
        try:
            if candidate:
                sha = candidate["files"][filename]["sha256"]
            else:
                halo.check_jar(halo.ROOT, name, target)
                sha = prod.digest(binary)
            if target["family"] == "fabric-modern":
                modern(args, name, target, cases, binary, sha, folder)
            elif target["family"] in halo.FML:
                native_matrix.run(args, target, cases, binary, sha, folder)
            else:
                mc = target["minecraft"]
                options = SimpleNamespace(mc=mc, jar=binary, deps=graphics_dir(args, name), headless=args.headless,
                    baseline=args.baseline / name if args.baseline else None,
                    cache=Path.home() / ".gradle/caches", libraries=args.libraries,
                    isolated=halo_isolated.settings(args),
                    java=args.java17 if halo_isolated.game_java(mc) == 17 else args.java21)
                legacy.run(options, folder, cases=cases, expected_sha=sha)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
            if target["family"] in halo.FML:
                cases = [(case.mode, case.pack) for case in cases]
            for i, (mode, pack) in enumerate(cases, 1):
                leaf = folder / f"{i:02d}-{mode}"
                if not (leaf / "case.json").exists():
                    evidence(leaf, target, mode, pack, binary, sha, exc)
        report(batch)
