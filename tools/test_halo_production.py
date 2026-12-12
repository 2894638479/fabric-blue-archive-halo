import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import halo_production as prod


class ProductionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.log = self.root / "run.log"
        self.sha = "a" * 64
        self.env = f"HALOTEST ENV profile=shader sha256={self.sha} shaders=true\n"
        (self.root / "screenshots").mkdir()
        for view in ("beacon", "player"):
            (self.root / f"screenshots/000_{view}.png").write_bytes(b"test")

    def test_production_evidence(self):
        def status(text, code=0):
            self.log.write_text(text, encoding="utf8")
            return prod.judge(self.root, code, "shader", self.sha)[0]

        ok = self.env + "HALOTEST PASS"
        self.assertEqual(status(ok), "PASS")
        self.assertEqual(status(self.env + "HALOTEST REVIEW"), "REVIEW")
        self.assertEqual(status(ok, code=1), "FAIL")
        for bad in ("HALOTEST PASS", self.env, ok.replace("true", "false"),
                    ok.replace(self.sha, "b" * 64), ok.replace("shader ", "iris-off ")):
            self.assertEqual(status(bad), "FAIL")
        (self.root / "screenshots/000_player.png").unlink()
        self.assertEqual(status(ok), "FAIL")

    def test_mod_identity_and_ambiguity(self):
        def mod(filename, mod_id):
            with zipfile.ZipFile(self.root / filename, "w") as z:
                z.writestr("fabric.mod.json", json.dumps({"id": mod_id}))

        mod("iris.jar", "other")
        mod("s.jar", "sodium")
        with self.assertRaises(FileNotFoundError):
            prod.graphics_mods(self.root)
        mod("i.jar", "iris")
        self.assertEqual({p.name for p in prod.graphics_mods(self.root)}, {"i.jar", "s.jar"})
        mod("extra.jar", "iris")
        with self.assertRaises(ValueError):
            prod.graphics_mods(self.root)

    def test_missing_graphics_is_not_a_pass(self):
        folder = self.root / "case"
        status = prod.run_case(folder, "iris-off", None, "26.2", [], self.root / "x.jar",
                               self.sha, None, self.root / "missing")
        self.assertEqual(status, "BLOCKED")
        self.assertFalse((folder / "run.log").exists())

    def test_shader_copy_is_isolated(self):
        pack = self.root / "test pack.zip"
        with zipfile.ZipFile(pack, "w") as z:
            z.writestr("shaders/test", b"fixture")
        (self.root / "config").mkdir()
        props = self.root / "config/iris.properties"
        prod.configure_shader(self.root, None)
        self.assertIn("enableShaders=false", props.read_text())
        prod.configure_shader(self.root, pack)
        self.assertIn("shaderPack=test pack.zip", props.read_text())
        self.assertEqual(prod.digest(pack), prod.digest(self.root / "shaderpacks" / pack.name))
