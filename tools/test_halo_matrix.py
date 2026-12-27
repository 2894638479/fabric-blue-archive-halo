import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile
from unittest.mock import patch

import halo_matrix as matrix
import halo_production as prod


def options(*argv):
    parser = argparse.ArgumentParser()
    matrix.configure(parser)
    return parser.parse_args(argv)


class MatrixTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.modern = {"family": "fabric-modern", "backend": "1.0.0-alpha.35.1", "minecraft": "26.2", "loader": "fabric",
                       "modMenu": "20.0.1"}
        self.targets = {"fabric-26.2": self.modern,
                        "fabric-1.21.1": {**self.modern, "family": "fabric-legacy", "minecraft": "1.21.1"}}

    def test_no_legacy_or_fabric_probe_for_java25_neo(self):
        modern = {"neoforge-26.2": dict(family="neoforge-modern", loader="neoforge", minecraft="26.2")}
        with self.assertRaisesRegex(ValueError, "Fabric client probe"):
            matrix.plan(options("neoforge-26.2"), modern)
        cfg = self.root / "modern.json"
        cfg.write_text(json.dumps({"neoforge-26.2": dict(instance="neo", bare=["bundle.jar"])}))
        jobs = matrix.plan(options("--native", str(cfg)), modern)
        self.assertEqual(["headless", "direct"], [c.mode for c in jobs["neoforge-26.2"]])
        with self.assertRaisesRegex(ValueError, "isolated"):
            matrix.plan(options("--native", str(cfg), "--runtime", "windows"), modern)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(set(matrix.plan(options("--all"), {**self.targets, **modern})), set(self.targets))

    def test_fabric_runtime_never_launches_a_native_target(self):
        native = {"family": "forge-yarn", "loader": "forge", "minecraft": "1.20.1"}
        targets = {**self.targets, "forge-1.20.1": native}
        with self.assertRaisesRegex(ValueError, "Fabric client probe"):
            matrix.plan(options("forge-1.20.1"), targets)
        log = io.StringIO()
        with redirect_stdout(log):
            plan = matrix.plan(options("--all"), targets)
        self.assertEqual(set(plan), set(self.targets))
        self.assertIn("SKIP: Fabric client probe cannot test forge-1.20.1", log.getvalue())

    def native(self):
        target = "forge-1.20.1"
        self.targets[target] = dict(family="forge-yarn", loader="forge", minecraft="1.20.1", loaderVersion="47.4.6")
        self.cfg = self.root / "native.json"
        self.install = dict(instance="game", bare=["host.jar", "klf.jar"], split=["core.jar", "split.jar"],
                            edit=[["client.jar", "kff.jar"], ["client-klf.jar", "klf.jar"]],
                            graphics=["oculus.jar", "embeddium.jar"])
        self.cfg.write_text(json.dumps({target: self.install}))
        return target

    def test_mixed_profiles_keep_native_mods_separate(self):
        name = self.native()
        args = options("fabric-1.21.1", name, "--native", str(self.cfg), "--pack", "test.zip",
                       "--graphics-for", name, "--headless", "fabric.jar")
        jobs = matrix.plan(args, self.targets)
        self.assertEqual(["bare", "menu", "full"], [m for m, _ in jobs["fabric-1.21.1"]])
        cases = jobs[name]
        self.assertEqual(["headless", "headless", "direct", "edit", "edit", "iris-off", "shader"],
                         [c.mode for c in cases])
        self.assertEqual([self.install["bare"], self.install["split"], self.install["bare"],
                          *self.install["edit"], *[self.install["bare"] + self.install["graphics"]] * 2],
                         [[p.name for p in c.mods] for c in cases])
        self.assertEqual((self.root / "game").resolve(), cases[0].instance)
        self.assertEqual(Path("test.zip"), cases[-1].pack)
        self.assertEqual([name], list(matrix.plan(options("--native", str(self.cfg)), self.targets)))

    def test_native_rejects_forced_desktop_fabric_and_bad_inputs(self):
        name = self.native()
        for extra in [("--runtime", "windows"), ("--mode", "menu"), ("--baseline", "base")]:
            with self.assertRaises(ValueError):
                matrix.plan(options(name, "--native", str(self.cfg), *extra), self.targets)
        for change in [dict(bare=["fabric-api.jar"]), dict(split=["a.jar", "dir/a.jar"]),
                       dict(bare=[]), dict(edit=["not-nested"]), dict(typo=True), dict(instance=None)]:
            self.cfg.write_text(json.dumps({name: self.install | change}))
            with self.subTest(change=change), self.assertRaises(ValueError):
                matrix.plan(options(name, "--native", str(self.cfg)), self.targets)

    def test_native_missing_jar_records_blocked_without_starting(self):
        name = self.native()
        args = options(name, "--native", str(self.cfg), "--mode", "direct")
        jar = self.root / "halo.jar"
        jar.write_bytes(b"halo")
        with patch("fml_smoke.launch") as launch:
            matrix.native_matrix.run(args, self.targets[name], matrix.plan(args, self.targets)[name],
                                     jar, prod.digest(jar), self.root / name)
            launch.assert_not_called()
        row, = matrix.report(self.root)
        self.assertEqual(("BLOCKED", "fml", "direct"), (row["result"], row["scope"], row["mode"]))
        self.assertIn("host.jar", row["reason"])

    def test_candidate_defaults_to_its_own_targets_and_passes_hash_to_native(self):
        name = self.native()
        version = "1.2.3"
        file = matrix.release.artifact_name(version, self.targets[name])
        receipt = dict(version=version, targets=[name], files={file: {"sha256": "d" * 64}})
        (self.root / "release.json").write_text(json.dumps(receipt))
        args = options("--native", str(self.cfg), "--candidate", str(self.root), "--sha", "e" * 40, "--mode", "full")
        with patch.object(matrix.release, "verify") as verify, patch.object(matrix.native_matrix, "run") as launch, \
                patch.object(matrix.halo, "properties", return_value={"mod_version": version}), \
                patch.object(matrix.prod, "WORK", self.root), redirect_stdout(io.StringIO()):
            self.assertEqual(1, matrix.verify(args, self.targets))  # no evidence from stub
            verify.assert_called_once_with(version, "e" * 40, self.root)
            launch.assert_called_once()
            self.assertEqual((self.root / file, "d" * 64), launch.call_args.args[3:5])

    def test_plan_is_per_target_and_ensures_control(self):
        targets = {**self.targets, "fabric-26.1": {**self.modern, "backend": None}}
        jobs = matrix.plan(options("--all", "--pack", "test.zip", "--graphics-for", "fabric-26.2"), targets)
        self.assertEqual([m for m, _ in jobs["fabric-26.2"]], ["bare", "menu", "full", "iris-off", "shader"])
        self.assertEqual([m for m, _ in jobs["fabric-1.21.1"]], ["bare", "menu", "full"])
        self.assertEqual(jobs["fabric-26.1"], [("bare", None), ("menu", None)])
        cases = matrix.plan(options("--mode", "full", "--iris-off"), self.targets)
        self.assertEqual([m for m, _ in cases["fabric-26.2"]], ["bare", "full", "iris-off"])

    def test_pipeline_target_adapters_and_headless_defaults(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        buffered = [f"fabric-1.21.{i}" for i in range(5, 9)]
        queued = ["fabric-1.21.9", "fabric-1.21.10"]
        self.assertEqual({targets[n]["adapter"] for n in buffered}, {"1.21.5"})
        self.assertEqual({(targets[n]["adapter"], targets[n]["renderHook"]) for n in queued}, {("1.21.9", "queued")})
        setup = targets["fabric-1.21.11"]
        self.assertEqual((setup["adapter"], setup["renderHook"]), ("1.21.11", "queued-setup"))
        names = buffered + queued + ["fabric-1.21.11"]
        self.assertEqual(matrix.plan(options(*names), targets), {n: [("bare", None), ("menu", None)] for n in names})
        props = matrix.halo.properties(matrix.halo.ROOT / "gradle.properties")
        for name in names:
            with self.subTest(name=name):
                self.assertFalse(matrix.halo.release_enabled(targets[name], props))
                with self.assertRaisesRegex(ValueError, "no game backend"):
                    matrix.plan(options(name, "--mode", "full"), targets)

    def test_shared_render_paths_keep_version_specific_mappings(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        fog = [targets[f"fabric-1.21.{i}"] for i in range(6, 9)]
        self.assertEqual({t["renderHook"] for t in fog}, {"pipeline-fog"})
        self.assertEqual(len({t["widenerSha256"] for t in fog}), len(fog))
        for t in fog:
            self.assertRegex(t["widenerSha256"], r"^[0-9a-f]{64}$")
        for name in ("fabric-26.1", "fabric-26.1.1", "fabric-26.1.2"):
            self.assertEqual(targets[name]["adapter"], "26.1")
            self.assertEqual(matrix.plan(options(name), targets)[name], [("bare", None), ("menu", None)])

    def test_direct_beacon_probe_is_opt_in_and_legacy_only(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        names = ["fabric-1.21.5", "fabric-1.21.1", "fabric-1.21.9", "fabric-1.21.10", "fabric-1.21.11"]
        jobs = matrix.plan(options(*names, "--mode", "bare", "--mode", "direct"), targets)
        self.assertEqual(jobs, {name: [("bare", None), ("direct", None)] for name in names})
        with self.assertRaisesRegex(ValueError, "requires legacy"):
            matrix.plan(options("fabric-26.2", "--mode", "direct"), targets)

    def test_distinct_headless_pins(self):
        props = matrix.halo.properties(matrix.halo.ROOT / "gradle.properties")
        pins = {props["kotlinmcui_headless_sha256"], props["kotlinmcui_headless_bundle_sha256"]}
        self.assertEqual(len(pins), 2)
        for sha in pins:
            self.assertRegex(sha, r"^[0-9a-f]{64}$")

    def test_single_core_and_one_host_per_profile(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        props = matrix.halo.properties(matrix.halo.ROOT / "gradle.properties")
        core = "KotlinMCUI:v" + props["kotlinmcui_version"]
        headless = self.root / "headless.jar"
        with zipfile.ZipFile(headless, "w") as jar:
            jar.writestr("fabric.mod.json", '{"id":"kotlinmcuibackend"}')
        props["kotlinmcui_headless_sha256"] = prod.digest(headless)
        with patch.object(prod, "cached_mod", side_effect=lambda _, group, name, version: name + ":" + version):
            for target in targets.values():
                if target["loader"] != "fabric":
                    for mode in ("bare", "menu", "full"):
                        with self.assertRaisesRegex(ValueError, "Fabric host"):
                            prod.ui_mods(self.root, target, props, mode, headless)
                    continue
                for mode in ("bare", "direct", "iris-off", "shader"):
                    self.assertEqual([core, headless], prod.ui_mods(self.root, target, props, mode, headless))
                menu = "modmenu:" + target["modMenu"]
                self.assertEqual([core, headless, menu], prod.ui_mods(self.root, target, props, "menu", headless))
                if target.get("backend"):
                    host = "KotlinMCUI-backend:v" + target["backend"] + "-fabric-" + target["minecraft"]
                    self.assertEqual([core, host, menu], prod.ui_mods(self.root, target, props, "full", headless))
                else:
                    with self.assertRaisesRegex(ValueError, "game backend"):
                        prod.ui_mods(self.root, target, props, "full", headless)

    def test_pinned_headless_bundle_uses_its_nested_core_only(self):
        bundle = self.root / "renamed.jar"
        with zipfile.ZipFile(bundle, "w") as jar:
            jar.writestr("fabric.mod.json", '{"id":"kotlinmcuibackend"}')
            jar.writestr("META-INF/jars/core.jar", b"core")
        props = {"kotlinmcui_headless_bundle_sha256": prod.digest(bundle)}
        with patch.object(prod, "cached_mod", return_value="menu") as resolve:
            self.assertEqual([bundle], prod.ui_mods(self.root, self.modern, props, "bare", bundle))
            resolve.assert_not_called()
            self.assertEqual([bundle, "menu"], prod.ui_mods(self.root, self.modern, props, "menu", bundle))
            resolve.assert_called_once_with(self.root, "com.terraformersmc", "modmenu", self.modern["modMenu"])
        with zipfile.ZipFile(bundle, "a") as jar:
            jar.writestr("unexpected", b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            prod.ui_mods(self.root, self.modern, props, "bare", bundle)

    def test_no_headless_does_not_silently_use_a_different_host(self):
        with self.assertRaisesRegex(FileNotFoundError, "Headless"):
            prod.ui_mods(self.root, self.modern, {}, "bare")
        wrong = self.root / "game.jar"
        with zipfile.ZipFile(wrong, "w") as jar:
            jar.writestr("fabric.mod.json", '{"id":"kotlinmcuibackend","entrypoints":{"modmenu":["Menu"]}}')
        with self.assertRaisesRegex(ValueError, "Headless"):
            prod.ui_mods(self.root, self.modern, {}, "menu", wrong)

    def test_changed_hook_and_adapter_select_their_real_owners(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        affected = matrix.halo.affected
        versions = {"26.1.2", "26.1.1", "26.1"}
        self.assertEqual(set(affected(targets, ["src/adapters/26.1/client/foo.kt"])),
                         {f"{loader}-{v}" for loader in ("fabric", "neoforge", "forge") for v in versions})
        fabric = {"fabric-" + v for v in versions | {"26.2"}}
        neo = {"neoforge-" + v for v in versions | {"26.2"}}
        official = {"forge-" + v for v in versions | {"26.2"}}
        self.assertEqual(set(affected(targets, ["builds/forge-modern/build.gradle"])), official)
        self.assertEqual(set(affected(targets, ["gradle/halo-fml-modern.gradle"])), neo | official)
        self.assertEqual(set(affected(targets, ["src/families/fabric-modern/client/kotlin/X.kt"])), fabric | neo | official)
        self.assertEqual(set(affected(targets, ["src/families/fabric-modern/client/fabric/kotlin/X.kt"])), fabric)
        self.assertEqual(set(affected(targets, ["src/loaders/neoforge/stages/modern/kotlin/X.kt"])), neo)
        self.assertEqual(set(affected(targets, ["builds/neoforge-modern/build.gradle"])), neo)
        forge = {"forge-1.20.1", "forge-1.20.4", "forge-1.20.6", "forge-1.21.1",
                 "forge-1.21.3", "forge-1.21.4"}
        neo_120 = {"neoforge-1.20.4", "neoforge-1.20.6"}
        enum = neo_120 | {f"neoforge-1.21.{i}" for i in range(1, 6)}
        forge_pipeline = {f"forge-1.21.{i}" for i in range(5, 9)}
        typed = {f"neoforge-1.21.{i}" for i in (6, 7, 8)}
        neo_queued = {f"neoforge-1.21.{i}" for i in (9, 10, 11)}
        queued = neo_queued | {f"forge-1.21.{i}" for i in (9, 10, 11)}
        self.assertEqual(set(affected(targets, ["src/loaders/fml/queued/kotlin/RenderHooks.kt"])), queued)
        self.assertEqual(set(affected(targets, ["src/loaders/neoforge/stages/typed/kotlin/X.kt"])), typed)
        self.assertEqual(set(affected(targets, ["src/loaders/neoforge/stages/enum/kotlin/X.kt"])),
                         enum)
        self.assertEqual(set(affected(targets, ["src/loaders/neoforge/stages/queued/kotlin/X.kt"])), neo_queued)
        self.assertEqual(set(affected(targets, ["src/loaders/fml/buffered/kotlin/X.kt"])),
                         typed | enum | forge | forge_pipeline)
        self.assertEqual(set(affected(targets, ["src/loaders/fml/phase.accesswidener"])),
                         forge | neo_120)
        pipeline = "src/families/fabric-legacy/hooks/pipeline/"
        shared = set(affected(targets, [pipeline + "kotlin/X.kt"]))
        fabric = set(affected(targets, [pipeline + "fabric/kotlin/X.kt"]))
        self.assertIn("fabric-1.21.5", fabric)
        self.assertEqual(shared - fabric, forge_pipeline | typed | queued | {"neoforge-1.21.5"})
        queued_hook = "src/families/fabric-legacy/hooks/queued/"
        fabric_queued = {"fabric-1.21.9", "fabric-1.21.10", "fabric-1.21.11"}
        self.assertEqual(set(affected(targets, [queued_hook + "java/X.java"])), fabric_queued | queued)
        self.assertEqual(set(affected(targets, [queued_hook + "fabric/kotlin/X.kt"])), fabric_queued)
        self.assertEqual(set(affected(targets, ["src/families/fabric-legacy/hooks/fog-1217/java/X.java"])),
                         {f"{loader}-1.21.{i}" for loader in ("fabric", "neoforge", "forge") for i in range(6, 11)})
        self.assertEqual(affected(targets, ["docs/release.md", "readme.md"]), [])
        for path in ["src/common/a.kt", "gradle/targets.json", "src/adapters/deleted/kotlin/x.kt"]:
            self.assertEqual(affected(targets, [path]), list(targets))

    def test_affected_never_narrows_a_candidate(self):
        with patch.object(matrix.halo, "changed_paths", return_value={"docs/versions.md"}) as changes:
            self.assertEqual({}, matrix.plan(options("--affected"), self.targets))
            changes.assert_called_once_with("HEAD")
            for argv in [["--candidate", "candidate", "--sha", "a" * 40], ["fabric-26.2"]]:
                with self.assertRaisesRegex(ValueError, "affected"):
                    matrix.plan(options(*argv, "--affected"), self.targets)

    def test_invalid_selections(self):
        for argv in [["fabric-26.2", "--all"], ["unknown"], ["--baseline", "fixture"],
                     ["fabric-1.21.1", "--baseline", "fixture", "--mode", "direct"],
                     ["fabric-1.21.1", "--iris-off", "--graphics-for", "fabric-26.2"],
                     ["--mode", "bare", "--mode", "bare"], ["--pack", "a.zip", "--pack", "./a.zip"],
                     ["--graphics-for", "fabric-26.2"], ["--candidate", "missing"], ["--sha", "a" * 40]]:
            with self.subTest(argv=argv), self.assertRaises(ValueError):
                matrix.plan(options(*argv), self.targets)

    def test_candidate_must_be_verified_and_contain_requested_target(self):
        (self.root / "release.json").write_text('{"version":"1","targets":["fabric-26.2"]}', encoding="utf-8")
        args = options("--all", "--candidate", str(self.root), "--sha", "a" * 40)
        with patch.object(matrix.release, "verify") as verify, patch.object(matrix, "run_targets") as run:
            with self.assertRaisesRegex(ValueError, "absent"):
                matrix.verify(args, self.targets)
            verify.assert_called_once_with("1", "a" * 40, self.root)
            run.assert_not_called()

    def test_mixed_candidate_routes_the_reviewed_jars_and_hashes(self):
        targets = {**self.targets, "fabric-1.20.1": {**self.targets["fabric-1.21.1"], "minecraft": "1.20.1"}}
        args = options("--all", "--candidate", str(self.root), "--sha", "a" * 40,
                       "--java17", "jdk17", "--java21", "jdk21")
        names = [matrix.release.artifact_name("1.2.3", t) for t in targets.values()]
        candidate = {"files": {name: {"sha256": c * 64} for name, c in zip(names, "abc")}}
        with patch.object(matrix.halo, "properties", return_value={"mod_version": "1.2.3"}), \
                patch.object(matrix.halo, "check_jar") as local, patch.object(matrix, "report"), \
                patch.object(matrix, "modern") as modern, patch.object(matrix.legacy, "run") as legacy:
            matrix.run_targets(args, targets, matrix.plan(args, targets), self.root / "results", candidate)
        local.assert_not_called()
        modern.assert_called_once()
        self.assertEqual(modern.call_args.args[4:6], (self.root / names[0], "a" * 64))
        self.assertEqual([(call.args[0].jar, call.args[0].java, call.kwargs["expected_sha"])
                          for call in legacy.call_args_list],
                         [(self.root / names[1], "jdk21", "b" * 64), (self.root / names[2], "jdk17", "c" * 64)])

    def test_legacy_graphics_keeps_pack_identity_and_separate_fixtures(self):
        name = "fabric-1.21.1"
        args = options(name, "--mode", "full", "--pack", "a.zip", "--pack", "b.zip",
                       "--deps", str(self.root), "--baseline", "old")
        (self.root / name).mkdir()
        jobs = matrix.plan(args, self.targets)
        self.assertEqual(jobs[name], [("bare", None), ("full", None), ("iris-off", None),
                                      ("shader", Path("a.zip")), ("shader", Path("b.zip"))])
        with patch.object(matrix.legacy, "run") as legacy, patch.object(matrix.halo, "check_jar"), \
                patch.object(prod, "digest", return_value="a" * 64), patch.object(matrix, "report"):
            matrix.run_targets(args, self.targets, jobs, self.root / "out")
        call = legacy.call_args
        self.assertEqual(call.kwargs["cases"], jobs[name])
        self.assertEqual(call.args[0].baseline, Path("old") / name)
        self.assertEqual(call.args[0].deps, self.root / name)

    def test_legacy_graphics_requires_iris_checks_for_every_shot_and_clean_exit(self):
        shots = self.root / "screenshots"
        shots.mkdir()
        for name in ("0000_beacon", "0001_player"):
            (shots / (name + ".png")).write_bytes(b"image")
        state = ("HALOPROBE GRAPHICS 0000_beacon shaders=true pack=Test.zip\n"
                 "HALOPROBE GRAPHICS 0001_player shaders=true pack=Test.zip\n")
        judge = matrix.legacy.judge
        with self.assertRaisesRegex(ValueError, "0002_backdrop"):
            judge(self.root, state + "HALOPROBE PASS bare", 0, "bare", "shader", None, "Test.zip")
        off = state.replace("true", "false").replace("Test.zip", "") + "HALOPROBE PASS bare"
        self.assertEqual(judge(self.root, off, 0, "bare", "iris-off", None), "PASS")
        state += "HALOPROBE GRAPHICS 0002_backdrop shaders=true pack=Test.zip\n"
        (shots / "0002_backdrop.png").write_bytes(b"image")
        log = state + "HALOPROBE PASS bare"
        self.assertEqual(judge(self.root, log, 0, "bare", "shader", None, "Test.zip"), "PASS")
        with self.assertRaisesRegex(ValueError, "Unverified Iris state"):
            judge(self.root, log.replace("true", "false").replace("Test.zip", ""), 0, "bare", "iris-off", None)
        self.assertEqual(judge(self.root, state + "HALOPROBE REVIEW bare", 0, "bare", "shader", None, "Test.zip"), "REVIEW")
        for bad, code in [(log, 1), (log.replace("true", "false", 1), 0), (state, 0),
                          (log.replace("Test.zip", "Another.zip", 1), 0),
                          (log.replace("Test.zip", "Test.zip.old"), 0),
                          (log.split("\n", 1)[1], 0), (log + "\nHALOPROBE FAIL", 0),
                          (log + "\nCannot read blue-archive-halo-beacon-cache.json; using defaults", 0),
                          (log + "\nCannot save blue-archive-halo-config.json", 0)]:
            with self.subTest(bad=bad, code=code), self.assertRaises(ValueError):
                judge(self.root, bad, code, "bare", "shader", None, "Test.zip")
        with self.assertRaises(ValueError):
            judge(self.root, "HALOPROBE REVIEW bare", 0, "bare", "none", None)

    def test_failed_target_does_not_skip_following_targets(self):
        with patch.object(matrix.halo, "check_jar", side_effect=[FileNotFoundError("jar"), ValueError("corrupt")]), \
                redirect_stdout(io.StringIO()):
            args = options("--all", "--mode", "bare")
            matrix.run_targets(args, self.targets, matrix.plan(args, self.targets), self.root)
        cases = matrix.report(self.root)
        self.assertEqual(sorted(r["result"] for r in cases), ["BLOCKED", "FAIL"])
        self.assertEqual(matrix.exit_code(cases, 2), 1)
        self.assertEqual(json.loads((self.root / "results.json").read_text(encoding="utf-8")), cases)

    def test_ui_evidence_and_summary(self):
        case = self.root / "fabric-26.2/01-full"
        (case / "screenshots").mkdir(parents=True)
        (case / "case.json").write_text(json.dumps(dict(profile="full", scope="ui", result="PASS")), encoding="utf8")
        log = case / "run.log"
        log.write_text("HALOUI PASS full", encoding="utf8")
        self.assertEqual(prod.judge_ui(case, 0, "full")[0], "FAIL")
        self.assertEqual(matrix.exit_code(matrix.report(self.root), 1), 2)
        (case / "screenshots/ui.png").write_bytes(b"evidence")
        log.write_text("HALOUI AVAILABLE true\nHALOUI OPEN hudHidden=true configUnchanged=true\n"
                       "HALOUI CLOSED hudHidden=false saved=true\nHALOUI PASS full", encoding="utf8")
        self.assertEqual(prod.judge_ui(case, 0, "full")[0], "PASS")
        self.assertEqual(prod.judge_ui(case, 1, "full")[0], "FAIL")
        self.assertEqual(prod.judge_ui(case, 0, "menu")[0], "FAIL")
        results = matrix.report(self.root)
        self.assertEqual(matrix.exit_code(results, 1), 0)
        self.assertEqual(matrix.exit_code(results, 2), 1)
        page = (self.root / "report.html").read_text(encoding="utf-8")
        self.assertIn("fabric-26.2/01-full/screenshots/ui.png", page)
        self.assertIn("fabric-26.2/01-full/run.log", page)
        self.assertIn('href="#case-0"', page)
        self.assertIn('id="case-0"', page)
        self.assertNotIn("信标截图", page)

    def test_menu_requires_a_disabled_factory_and_no_probe_failure(self):
        log = self.root / "run.log"
        log.write_text("HALOUI PASS menu", encoding="utf-8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu")[0], "FAIL")
        for state in ["", "HALOUI AVAILABLE true\n"]:
            log.write_text(state + "HALOUI FACTORY null\nHALOUI PASS menu", encoding="utf-8")
            self.assertEqual(prod.judge_ui(self.root, 0, "menu")[0], "FAIL")
        log.write_text("HALOUI AVAILABLE false\nHALOUI FACTORY null\nHALOUI PASS menu", encoding="utf-8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu")[0], "PASS")
        log.write_text("HALOUI FAIL Timed out waiting for TITLE", encoding="utf-8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu"), ("FAIL", "Timed out waiting for TITLE"))

    def test_failed_menu_registration_is_not_a_headless_pass(self):
        error = "Mod blue-archive-halo provides a broken implementation of ModMenuApi"
        (self.root / "run.log").write_text(
            error + "\nHALOUI AVAILABLE false\nHALOUI FACTORY null\nHALOUI PASS menu", encoding="utf8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu")[0], "FAIL")
        with self.assertRaisesRegex(ValueError, "Mod Menu rejected"):
            matrix.legacy.judge(self.root, error + "\nHALOPROBE PASS menu", 0, "menu", "none", None)

    def test_normal_client_skips_first_run_prompt_in_its_own_instance(self):
        binary = self.root / "halo.jar"
        binary.write_bytes(b"client")
        folder = self.root / "ui"
        with patch.object(prod, "launch", return_value=("PASS", "opened")) as launch, redirect_stdout(io.StringIO()):
            prod.run_case(folder, "full", None, "26.2", [], binary, prod.digest(binary), None, self.root)
        self.assertEqual(launch.call_args.kwargs["ui_binary"], folder / "mods/halo.jar")
        self.assertIn("onboardAccessibility:false", (folder / "options.txt").read_text(encoding="ascii"))
        self.assertFalse((self.root / "options.txt").exists())

    def test_copied_jar_mismatch_never_launches(self):
        binary = self.root / "halo.jar"
        binary.write_bytes(b"changed")
        with patch.object(prod, "launch") as launch, redirect_stdout(io.StringIO()):
            status = prod.run_case(self.root / "check", "menu", None, "26.2", [], binary,
                                   "0" * 64, None, self.root)
        self.assertEqual(status, "FAIL")
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
