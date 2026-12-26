import json
import tempfile
import unittest
from pathlib import Path

import halo_report


class HaloReportTests(unittest.TestCase):
    def test_full_ui_requires_page_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "03-full"
            shots = folder / "screenshots"
            shots.mkdir(parents=True)
            (folder / "case.json").write_text('{"profile":"full","result":"PASS","loader":"0.19.5"}', encoding="utf8")
            for name in ("0000_beacon.png", "0001_player.png"):
                (shots / name).write_bytes(b"png")
            self.assertEqual(halo_report.collect(root)[0]["status"], "REVIEW")
            (shots / "ui.png").write_bytes(b"png")
            cases = halo_report.collect(root)
            self.assertEqual(cases[0]["status"], "PASS")
            page = halo_report.render(root, cases)
            self.assertIn("screenshots/ui.png", page)
            self.assertIn("0.19.5", page)

    def test_cases_metadata_images_and_escaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = 'case-one'
            folder = root / name
            (folder / 'screenshots').mkdir(parents=True)
            (folder / 'case.json').write_text(json.dumps({
                'profile': 'vanilla', 'minecraft': '26.2', 'jar': 'core.jar',
                'sha256': 'abc', 'shader': None, 'mods': ['a'], 'result': 'PASS',
                'reason': '<b>safe</b>'}), encoding='utf-8')
            (folder / 'screenshots' / 'x_beacon.png').write_bytes(b'png')
            (folder / 'screenshots' / 'x_player.png').write_bytes(b'png')
            (folder / 'run.log').write_text('ok', encoding='utf-8')
            (root / 'not-a-case').mkdir()
            cases = halo_report.collect(root)
            page = halo_report.render(root, cases)
            self.assertEqual(len(cases), 1)
            self.assertIn('vanilla', page)
            self.assertIn('26.2', page)
            self.assertIn('x_beacon.png', page)
            self.assertNotIn('灰色背景对照', page)
            (folder / 'screenshots/0002_backdrop.png').write_bytes(b'png')
            control = halo_report.render(root, halo_report.collect(root))
            self.assertIn("灰色背景对照", control)
            self.assertIn("0002_backdrop.png", control)
            self.assertIn('run.log', page)
            self.assertIn('&lt;b&gt;safe&lt;/b&gt;', page)
            self.assertNotIn('<script>', page)

    def test_missing_screenshot_downgrades_pass_and_unknown_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, status in [('missing', 'PASS'), ('unknown', 'MAYBE')]:
                folder = root / name
                folder.mkdir()
                (folder / 'case.json').write_text(json.dumps({'result': status}), encoding='utf-8')
            cases = halo_report.collect(root)
            self.assertEqual([c['status'] for c in cases], ['REVIEW', 'UNKNOWN'])
            page = halo_report.render(root, cases)
            self.assertIn('截图缺失', page)
            self.assertIn('UNKNOWN', page)
            self.assertIn('缺失', page)


if __name__ == '__main__':
    unittest.main()
