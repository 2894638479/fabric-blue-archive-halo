from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import fml
import fml_smoke as smoke
import halo
import native_compare as compare


class NativeComparisonTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.root = self.work / "preflight"
        self.key = "neoforge-26.2"
        self.target = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())[self.key]
        self.targets = {self.key: self.target, "fabric-26.2": {"family": "fabric-modern"}}
        self.render = {fml.MIXINS: b"mixins"}
        self.dispatch = {"callback.class": b"current"}
        self.enterContext(patch("fml_render.load", return_value=(self.render, "a" * 64)))
        self.enterContext(patch("fml_smoke.pass_payload", return_value=self.dispatch))

    def add(self, i, mode, **overrides):
        folder = self.root / "batches" / f"20261215-000000-{i:06d}" / self.key
        for name in ("mods", "config", "screenshots"):
            (folder / name).mkdir(parents=True)
        render = mode in ("cached", "direct")
        row = dict(target=self.key, profile=smoke.profile_id(self.target), java=25,
                   result="PASS", dispatch=mode == "dispatch", render=mode if render else None)
        if render:
            row["source_sha256"] = "a" * 64
            config = {"special": {"clientCache": mode == "cached"}}
            (folder / "config" / smoke.CONFIG).write_text(json.dumps(config))
        row.update(overrides)
        (folder.parent / "summary.json").write_text(json.dumps(dict(scope="preflight", results=[row])))
        jar = folder / "mods/halo-probe.jar"
        with zipfile.ZipFile(jar, "w") as archive:
            for path, content in (self.render if render else self.dispatch).items():
                archive.writestr(path, content)
        (folder / "isolated.json").write_text(json.dumps({"mods": {jar.name: smoke.digest(jar)}}))
        marker = "component pixels " + mode if render else "one beacon callback per frame"
        (folder / "run.log").write_text(
            "HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
            "FMLPROBE Java 25 world\nFMLPROBE fixture sections refreshed\nFMLPROBE fixture ready\n"
            f"FMLPROBE {marker}\nFMLPROBE PREFLIGHT world and cameras ready\n")
        png = halo.ROOT / "src/common/resources/assets/blue-archive-halo/textures/pure_white.png"
        for shot in ("beacon", "player"):
            (folder / "screenshots" / (shot + ".png")).write_bytes(png.read_bytes())
        return folder

    def cells(self):
        return compare.summarize(self.root, self.targets)["targets"][self.key]

    def test_separate_results_with_no_launch_or_installed_mod_evidence(self):
        for i, mode in enumerate(compare.MODES):
            self.add(i, mode)
        self.add(9, "vanilla", result="FAIL")
        with patch("fml_smoke.WORK", self.work), patch("fml_smoke.launch") as launch, redirect_stdout(io.StringIO()):
            compare.run(self.targets)
        launch.assert_not_called()
        data = json.loads((self.root / "compare.json").read_bytes())
        self.assertEqual(data["scope"], "preflight-comparison")
        self.assertEqual(list(data["targets"]), [self.key])
        cells = data["targets"][self.key]
        self.assertEqual([c["result"] for c in cells.values()], ["PASS"] * 3)
        html = (self.root / "compare.html").read_text(encoding="utf8")
        self.assertIn("未安装完整", html)
        self.assertEqual(html.count("<img "), 6)
        self.assertFalse(list(self.work.rglob("case.json")))
        self.assertFalse(list(self.work.glob("status*")))

    def test_newer_error_or_changed_jar_does_not_fall_back(self):
        self.add(0, "direct")
        self.add(1, "direct", result="FAIL", error="<img onerror=bad>")
        self.add(2, "cached", source_sha256="b" * 64)
        cells = self.cells()
        self.assertEqual(cells["direct"]["result"], "FAIL")
        self.assertNotIn("player", cells["direct"])
        self.assertEqual(cells["cached"]["result"], "REVIEW")
        self.assertEqual(cells["dispatch"]["result"], "MISSING")
        self.assertNotIn("<img ", compare.render(compare.summarize(self.root, self.targets)))

    def test_rechecks_config_probe_and_capture(self):
        cached = self.add(1, "cached")
        direct = self.add(2, "direct")
        dispatch = self.add(3, "dispatch")
        (cached / "config" / smoke.CONFIG).write_text('{"special":{"clientCache":false}}')
        (direct / "screenshots/player.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (dispatch / "mods/halo-probe.jar").write_bytes(b"changed")
        self.assertEqual([c["result"] for c in self.cells().values()], ["REVIEW"] * 3)

    def test_rechecks_callback_bytes_and_render_marker(self):
        self.add(1, "dispatch")
        folder = self.add(2, "cached")
        self.dispatch["callback.class"] = b"new"
        log = folder / "run.log"
        log.write_text(log.read_text().replace("pixels cached", "pixels direct"))
        cells = self.cells()
        self.assertEqual(cells["dispatch"]["result"], "REVIEW")
        self.assertEqual(cells["cached"]["result"], "REVIEW")

    def test_incomplete_run_and_unreadable_newer_batch(self):
        self.add(1, "direct")
        self.add(2, "cached", result="RUNNING")
        newer = self.add(3, "dispatch")
        (newer.parent / "summary.json").write_text("{")
        cells = self.cells()
        self.assertEqual(cells["direct"]["result"], "REVIEW")
        self.assertEqual(cells["cached"]["result"], "RUNNING")
        self.assertEqual(cells["dispatch"]["result"], "MISSING")
