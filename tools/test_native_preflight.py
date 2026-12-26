import argparse
import io
import json
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import fml_smoke
import halo
import native_preflight as batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.parser = argparse.ArgumentParser()
        batch.configure(self.parser)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def args(self, *argv):
        return self.parser.parse_args([str(x) for x in argv])

    def profile(self, root, key):
        name = fml_smoke.profile_id(self.targets[key])
        path = root / "versions" / name / (name + ".json")
        path.parent.mkdir(parents=True)
        path.touch()

    def test_dry_plan_filters_to_supported_targets_and_never_loads_a_jar(self):
        args = self.args("--all", "--plan")
        tasks = {name: dispatch for name, _, _, dispatch in batch.plan(args, self.targets)}
        self.assertEqual(set(tasks), {n for n, t in self.targets.items() if t["loader"] != "fabric"})
        self.assertTrue(all(tasks.values()))
        vanilla = batch.plan(self.args("--all", "--vanilla", "--plan"), self.targets)
        self.assertEqual({name for name, _, _, enabled in vanilla if not enabled}, set(tasks))
        for key in ("forge-1.20.1", "forge-1.21.1", "neoforge-1.21.4", "neoforge-1.21.8"):
            self.assertIn("渲染器注册", batch.checks(self.targets[key], True))
            self.assertEqual("原版场景", batch.checks(self.targets[key], False))
        for key in ("fabric-26.2", "fabric-1.20.1"):
            self.assertNotIn(key, tasks)
            with self.assertRaisesRegex(ValueError, "not a preflight target"):
                batch.plan(self.args(key, "--plan"), self.targets)
        with patch("fml_smoke.preflight") as launch, patch("fml_smoke.WORK", self.work), redirect_stdout(io.StringIO()):
            self.assertEqual(batch.run(args, self.targets), 0)
            launch.assert_not_called()
            self.assertEqual(list(self.work.iterdir()), [])

    def test_render_probe_has_separate_evidence_and_no_dispatch_or_backend(self):
        key = "neoforge-26.2"
        self.profile(self.work, key)
        args = self.args(key, "--instance", self.work, "--render", "cached", "--offline")
        self.assertFalse(batch.plan(args, self.targets)[0][3])
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.args(key, "--render", "cached", "--vanilla")

        def probe(folder, options, target, *, render):
            self.assertFalse(options.mod or options.check_pass or options.pack or options.sha or options.candidate)
            self.assertEqual(render, "cached")
            self.assertEqual(options.mode, "preflight")
            return "a" * 64

        with patch("fml_smoke.preflight", side_effect=probe), patch("fml_smoke.WORK", self.work), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(batch.run(args, self.targets), 0)
        report, = (self.work / "preflight/batches").glob("*/report.html")
        self.assertIn("未安装完整 Halo", report.read_text(encoding="utf8"))
        summary = json.loads((report.parent / "summary.json").read_bytes())
        self.assertEqual(summary["scope"], "preflight")
        row, = summary["results"]
        self.assertEqual((row["source_sha256"], row["render"], row["dispatch"]), ("a" * 64, "cached", False))
        self.assertFalse(list(self.work.rglob("case.json")))

    def test_affected_shares_only_the_selected_adapter(self):
        with patch("halo.changed_paths", return_value=["src/adapters/26.2/client/java/X.java"]):
            tasks = batch.plan(self.args("--affected", "--plan"), self.targets)
        self.assertEqual({k for k, *_ in tasks}, {"neoforge-26.2", "forge-26.2"})
        with patch("halo.changed_paths", return_value=["docs/release.md"]):
            self.assertEqual(batch.plan(self.args("--affected"), self.targets), [])

    def test_exact_unambiguous_profiles_before_any_launch(self):
        a, b = self.work / "a", self.work / "b"
        key = "forge-26.2"
        self.profile(a, key)
        self.profile(a, "neoforge-26.2")
        self.profile(b, key)
        with self.assertRaisesRegex(ValueError, "more than one instance"):
            batch.plan(self.args(key, "--instance", a, "--instance", b), self.targets)
        with patch("fml_smoke.preflight") as launch, self.assertRaisesRegex(ValueError, "missing installed profile"):
            batch.run(self.args(key, "forge-26.1.2", "--instance", b), self.targets)
        launch.assert_not_called()
        task, = batch.plan(self.args(key, "--instance", b, "--instance", b, "--vanilla"), self.targets)
        self.assertEqual(task, (key, "26.2-forge-" + self.targets[key]["loaderVersion"], b.resolve(), False))

    def test_failure_is_kept_and_does_not_downgrade_or_hide_later_checks(self):
        first, second = "forge-1.21.11", "forge-1.20.4"
        a, b = self.work / "a", self.work / "b"
        self.profile(a, first)
        self.profile(b, second)
        args = self.args(first, second, "--instance", a, "--instance", b, "--offline")

        def probe(folder, options, target):
            self.assertTrue(options.offline)
            self.assertFalse(options.mod or options.pack or options.candidate or options.sha)
            self.assertEqual(options.mode, "preflight")
            folder.mkdir()
            (folder / "run.log").touch()
            if options.target == first:
                self.assertEqual(options.instance, a.resolve())
                self.assertTrue(options.check_pass)
                raise ValueError("missing <mixin>")
            self.assertEqual(options.instance, b.resolve())
            self.assertTrue(options.check_pass)

        with patch("fml_smoke.preflight", side_effect=probe) as launch, patch("fml_smoke.WORK", self.work), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(batch.run(args, self.targets), 1)
        self.assertEqual(launch.call_count, 2)
        report, = (self.work / "preflight/batches").glob("*/report.html")
        self.assertIn("missing &lt;mixin&gt;", report.read_text(encoding="utf8"))
        summary = json.loads((report.parent / "summary.json").read_bytes())
        self.assertEqual(summary["scope"], "preflight")
        self.assertEqual([r["result"] for r in summary["results"]], ["FAIL", "PASS"])
        self.assertFalse(list(self.work.rglob("case.json")))
        self.assertFalse((self.work / "matrix").exists())
