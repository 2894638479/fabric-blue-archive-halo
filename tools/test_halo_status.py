import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import halo_status as status
import release


class StatusTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.target = "fabric-26.1.1"
        self.binary = {"jar": "halo.jar", "binary": "PASS", "sha256": hashlib.sha256(b"jar").hexdigest()}
        self.selected = {self.target: self.binary}

    def record(self, day, mode="bare", result="PASS", **extras):
        batch = self.work / "matrix" / f"202612{day:02d}-120000-000000"
        folder = batch / self.target / f"01-{mode}"
        (folder / "mods").mkdir(parents=True)
        (folder / "mods/halo.jar").write_bytes(b"jar")
        (folder / "run.log").write_text("test", encoding="utf8")
        (folder / "screenshots").mkdir()
        for shot in ("player", "beacon"):
            (folder / f"screenshots/test_{shot}.png").write_bytes(b"pixels")
        data = dict(minecraft="26.1.1", jar="halo.jar", sha256=self.binary["sha256"],
                    profile=mode, result=result, runtime="isolated")
        (folder / "case.json").write_text(json.dumps({**data, **extras}), encoding="utf8")
        (batch / "report.html").touch()
        return folder

    def records(self):
        return status.latest(self.work, self.selected)[self.target]

    def test_latest_failure_wins_without_accepting_other_files(self):
        self.record(2, result="FAIL")
        self.record(1, mode="vanilla")
        self.record(3, sha256="0" * 64)
        self.record(4, jar="different.jar")
        self.record(5, minecraft="26.1.2")
        row, = self.records()
        self.assertEqual(row["result"], "FAIL")
        self.assertTrue(row["url"].endswith("/report.html#case-0"))
        self.binary["binary"] = "MISSING"
        self.assertEqual(self.records(), [])

    def test_isolation_does_not_overwrite_native_results(self):
        self.record(1, result="FAIL", runtime="windows")
        self.record(2)
        self.assertEqual({c["runtime"]: c["result"] for c in self.records()},
                         {"windows": "FAIL", "isolated": "PASS"})

    def test_missing_or_changed_evidence_requires_review(self):
        folder = self.record(1)
        self.assertEqual(self.records()[0]["result"], "PASS")
        (folder / "screenshots/test_player.png").unlink()
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        (self.record(2) / "mods/halo.jar").write_bytes(b"changed")
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        (self.record(3) / "run.log").unlink()
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        self.record(4, result="BLOCKED")
        self.assertEqual(self.records()[0]["result"], "BLOCKED")

    def test_pack_results_and_registries_remain_separate(self):
        self.record(1, "shader", shader="A.zip")
        self.record(2, "shader", "BLOCKED", shader="B<1>.zip")
        self.record(3, "shader", "REVIEW", shader="A.zip")
        self.record(4, "iris-off")
        cases = self.records()
        self.assertEqual({c["pack"]: c["result"] for c in cases},
                         {"A.zip": "REVIEW", "B<1>.zip": "BLOCKED", "": "PASS"})
        row = dict(**self.binary, cases=cases, releaseReady=False, backend=None, family="fabric-modern")
        html = status.render(dict(commit=None, targets={self.target: row}))
        self.assertIn("B&lt;1&gt;.zip", html)
        self.assertIn("仅构建", html)
        self.assertNotIn("可列候选", html)

    def test_shader_pass_needs_exact_staged_pack_and_legacy_backdrop(self):
        pack = "Test Pack.zip"
        digest = hashlib.sha256(b"shader").hexdigest()
        folder = self.record(1, "shader", shader=pack, shader_sha256=digest)
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        (folder / "shaderpacks").mkdir()
        file = folder / "shaderpacks" / pack
        file.write_bytes(b"shader")
        self.assertEqual(self.records()[0]["result"], "PASS")
        file.write_bytes(b"changed")
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        # A case may not borrow a matching archive outside its own shaderpacks.
        (folder / pack).write_bytes(b"shader")
        metadata = folder / "case.json"
        data = json.loads(metadata.read_bytes())
        data["shader"] = "../" + pack
        metadata.write_text(json.dumps(data), encoding="utf8")
        self.assertEqual(self.records()[0]["result"], "REVIEW")

        self.target = "fabric-1.21.7"
        self.selected = {self.target: self.binary}
        older = self.record(2, "shader", shader=pack, shader_sha256=digest, minecraft="1.21.7")
        (older / "shaderpacks").mkdir()
        (older / "shaderpacks" / pack).write_bytes(b"shader")
        self.assertEqual(self.records()[0]["result"], "REVIEW")
        (older / "screenshots/0002_backdrop.png").write_bytes(b"png")
        self.assertEqual(self.records()[0]["result"], "PASS")

    def test_comparison_keeps_the_latest_negative_and_separate_environments(self):
        self.record(1)
        self.record(2, result="FAIL")
        self.record(3, runtime="windows")
        self.record(4, "menu")
        self.record(5, "shader", "BLOCKED", shader='A<bad>.zip')
        row = {"cases": self.records()}
        page = status.comparison({"targets": {self.target: row}})
        self.assertNotIn("20261201-", page)
        self.assertNotIn("20261204-", page)
        self.assertIn("20261202-120000-000000/fabric-26.1.1/01-bare/screenshots/test_player.png", page)
        self.assertIn("20261203-120000-000000/fabric-26.1.1/01-bare/screenshots/test_beacon.png", page)
        self.assertIn("A&lt;bad&gt;.zip", page)
        self.assertNotIn("A<bad>.zip", page)
        self.assertIn('class="FAIL"', page)
        self.assertIn('class="attention"', page)
        self.assertIn('class="clean"', page)
        self.assertEqual(status.comparison({"targets": {}}), "")

    def test_public_coverage_does_not_change_release_approval(self):
        targets = {self.target: dict(minecraft="26.1.1", family="fabric-modern", releaseReady=False)}
        public = {k: dict(id=k, minecraft=["26.1.1"]) for k in ("core", "headless", "bundle")}
        (self.work / "gradle.properties").touch()
        with patch.object(status, "binaries", return_value=self.selected), patch(
                "halo_coverage.coverage", return_value=public) as lookup:
            local = status.summary(self.work, targets)
            lookup.assert_not_called()
            self.assertIsNone(local["modrinth"])
            report = status.summary(self.work, targets, modrinth=["split", "bundle"])
            self.assertEqual(report["targets"][self.target]["missing"], [])
            self.assertFalse(report["targets"][self.target]["releaseReady"])
            public["headless"]["minecraft"] = ["26.1.10"]
            report = status.summary(self.work, targets, modrinth=["split", "bundle"])
            self.assertEqual(report["targets"][self.target]["missing"], ["headless"])
            self.assertIn("缺 headless", status.render(report))

    def test_candidate_requires_verified_sha_and_limits_targets(self):
        with self.assertRaises(ValueError):
            status.binaries(self.work, {}, self.work)
        with self.assertRaises(ValueError):
            status.binaries(self.work, {}, sha="f" * 40)
        (self.work / "gradle.properties").write_text("mod_version=1.2.3", encoding="utf8")
        files = {"halo.jar": {"target": self.target, "sha256": self.binary["sha256"]}}
        (self.work / "release.json").write_text(json.dumps({"files": files}), encoding="utf8")
        with patch.object(release, "verify") as verify:
            selected = status.binaries(self.work, {"unrelated": {}}, self.work, "f" * 40)
            verify.assert_called_once_with("1.2.3", "f" * 40, self.work)
            self.assertEqual(selected, self.selected)
            verify.side_effect = ValueError("invalid")
            with self.assertRaisesRegex(ValueError, "invalid"):
                status.binaries(self.work, {}, self.work, "f" * 40)
