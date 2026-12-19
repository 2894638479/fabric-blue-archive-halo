import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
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
        self.modern = {"family": "fabric-modern", "uiAdapter": "alpha32", "minecraft": "26.2", "loader": "fabric"}
        self.targets = {"fabric-26.2": self.modern,
                        "fabric-1.21.1": {**self.modern, "family": "fabric-legacy", "minecraft": "1.21.1"}}

    def test_plan_is_per_target_and_ensures_control(self):
        targets = {**self.targets, "fabric-26.1": {**self.modern, "uiAdapter": None}}
        jobs = matrix.plan(options("--all", "--pack", "test.zip", "--graphics-for", "fabric-26.2"), targets)
        self.assertEqual([m for m, _ in jobs["fabric-26.2"]], ["bare", "menu", "full", "iris-off", "shader"])
        self.assertEqual([m for m, _ in jobs["fabric-1.21.1"]], ["bare", "menu", "full"])
        self.assertEqual(jobs["fabric-26.1"], [("bare", None)])
        cases = matrix.plan(options("--mode", "full", "--iris-off"), self.targets)
        self.assertEqual([m for m, _ in cases["fabric-26.2"]], ["bare", "full", "iris-off"])

    def test_pipeline_target_adapters_and_bare_only_defaults(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        buffered = ["fabric-1.21.5", "fabric-1.21.7", "fabric-1.21.8"]
        queued = ["fabric-1.21.9", "fabric-1.21.10"]
        self.assertEqual({targets[n]["adapter"] for n in buffered}, {"1.21.5"})
        self.assertEqual({(targets[n]["adapter"], targets[n]["renderHook"]) for n in queued}, {("1.21.9", "queued")})
        setup = targets["fabric-1.21.11"]
        self.assertEqual((setup["adapter"], setup["renderHook"]), ("1.21.11", "queued-setup"))
        names = buffered + queued + ["fabric-1.21.11"]
        self.assertEqual(matrix.plan(options(*names), targets), {n: [("bare", None)] for n in names})
        for name in names:
            with self.subTest(name=name):
                self.assertFalse(matrix.halo.release_enabled(targets[name]))
                with self.assertRaisesRegex(ValueError, "no GUI"):
                    matrix.plan(options(name, "--mode", "full"), targets)

    def test_direct_beacon_probe_is_opt_in_and_legacy_only(self):
        targets = matrix.halo.check(matrix.halo.ROOT)
        names = ["fabric-1.21.5", "fabric-1.21.1", "fabric-1.21.9", "fabric-1.21.10", "fabric-1.21.11"]
        jobs = matrix.plan(options(*names, "--mode", "bare", "--mode", "direct"), targets)
        self.assertEqual(jobs, {name: [("bare", None), ("direct", None)] for name in names})
        with self.assertRaisesRegex(ValueError, "requires legacy"):
            matrix.plan(options("fabric-26.2", "--mode", "direct"), targets)

    def test_spi35_pins_only_the_full_runtime(self):
        jars = {"fabric-loader": Path("base-loader"), "fabric-language-kotlin": Path("base-kotlin")}
        targets = matrix.halo.check(matrix.halo.ROOT)
        props = matrix.halo.properties(matrix.halo.ROOT / "gradle.properties")
        target = targets["fabric-26.2"]
        with patch.object(prod, "cached_mod", side_effect=lambda _, group, name, version: name + ":" + version) as cache:
            for mode in ["bare", "menu", "iris-off", "shader"]:
                self.assertEqual(tuple(jars.values()), matrix.ui_runtime(self.root, target, jars, mode))
            self.assertEqual(tuple(jars.values()), matrix.ui_runtime(self.root, targets["fabric-26.1"], jars, "full"))
            cache.assert_not_called()
            self.assertEqual(("fabric-loader:0.19.5", "fabric-language-kotlin:1.14.1+kotlin.2.4.20"),
                             matrix.ui_runtime(self.root, target, jars, "full"))
            self.assertEqual(["KotlinMCUI:v1.0.0-alpha.35.1", "KotlinMCUI-backend:v1.0.0-alpha.35.1-fabric-26.2"],
                             prod.ui_mods(self.root, target, props, "full")[1:])
            old = targets["fabric-1.20.1"]
            self.assertEqual(("fabric-loader:0.19.5", "fabric-language-kotlin:1.14.1+kotlin.2.4.20"),
                             matrix.ui_runtime(self.root, old, jars, "full"))
            self.assertEqual(["KotlinMCUI:v1.0.0-alpha.35.1", "KotlinMCUI-backend:v1.0.0-alpha.35.1-fabric-1.20.1"],
                             prod.ui_mods(self.root, old, props, "full")[1:])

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

    def test_legacy_graphics_requires_both_iris_checks_and_clean_exit(self):
        shots = self.root / "screenshots"
        shots.mkdir()
        for name in ("0000_beacon", "0001_player"):
            (shots / (name + ".png")).write_bytes(b"image")
        state = "HALOPROBE GRAPHICS 0000_beacon shaders=true\nHALOPROBE GRAPHICS 0001_player shaders=true\n"
        log = state + "HALOPROBE PASS bare"
        judge = matrix.legacy.judge
        self.assertEqual(judge(self.root, log, 0, "bare", "shader", None), "PASS")
        self.assertEqual(judge(self.root, log.replace("true", "false"), 0, "bare", "iris-off", None), "PASS")
        self.assertEqual(judge(self.root, state + "HALOPROBE REVIEW bare", 0, "bare", "shader", None), "REVIEW")
        for bad, code in [(log, 1), (log.replace("true", "false", 1), 0), (state, 0),
                          (log.split("\n", 1)[1], 0), (log + "\nHALOPROBE FAIL", 0),
                          (log + "\nCannot read blue-archive-halo-beacon-cache.json; using defaults", 0),
                          (log + "\nCannot save blue-archive-halo-config.json", 0)]:
            with self.subTest(bad=bad, code=code), self.assertRaises(ValueError):
                judge(self.root, bad, code, "bare", "shader", None)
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
        log.write_text("HALOUI OPEN hudHidden=true configUnchanged=true\n"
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
        log.write_text("HALOUI FACTORY null\nHALOUI PASS menu", encoding="utf-8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu")[0], "PASS")
        log.write_text("HALOUI FAIL Timed out waiting for TITLE", encoding="utf-8")
        self.assertEqual(prod.judge_ui(self.root, 0, "menu"), ("FAIL", "Timed out waiting for TITLE"))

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
