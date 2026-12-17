import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import halo_production as prod
import legacy_production as legacy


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

    def test_launcher_fallback_requires_mojang_hash(self):
        loader = self.root / "loader.jar"
        with zipfile.ZipFile(loader, "w") as z:
            z.writestr("fabric-installer.json", '{"libraries": {}}')
        loom = self.root / "fabric-loom"
        (loom / "mc").mkdir(parents=True)
        (loom / "assets/indexes").mkdir(parents=True)
        (loom / "assets/indexes/mc-test.json").write_text("{}")
        client = loom / "mc/minecraft-client.jar"
        client.write_bytes(b"client")
        libraries = self.root / "launcher"
        jar = libraries / "test/lib/1/lib-1.jar"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(b"library")
        artifact = {"path": jar.relative_to(libraries).as_posix(), "sha1": prod.digest(jar, "sha1")}
        info = {"id": "mc", "assetIndex": {"id": "test"},
                "downloads": {"client": {"sha1": prod.digest(client, "sha1")}},
                "libraries": [{"name": "test:lib:1", "downloads": {"artifact": artifact}}]}
        (loom / "mc/mojang_minecraft_info.json").write_text(json.dumps(info))
        with self.assertRaises(ValueError):
            prod.classpath(self.root, loader, "mc")
        cp, _, _ = prod.classpath(self.root, loader, "mc", libraries)
        self.assertEqual(cp, [loader, jar, client])
        jar.write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            prod.classpath(self.root, loader, "mc", libraries)

    def test_fabric_overrides_vanilla_but_not_native_classifiers(self):
        loader = self.root / "loader.jar"
        with zipfile.ZipFile(loader, "w") as z:
            z.writestr("fabric-installer.json", '{"libraries":{"common":[{"name":"test:lib:2"}]}}')
        sha = hashlib.sha1(b"fabric").hexdigest()
        replacement = self.root / "modules-2/files-2.1/test/lib/2" / sha / "lib-2.jar"
        replacement.parent.mkdir(parents=True)
        replacement.write_bytes(b"fabric")
        native = self.root / "lib-1-natives-windows.jar"
        native.write_bytes(b"natives")
        loom = self.root / "fabric-loom"
        (loom / "mc").mkdir(parents=True)
        (loom / "assets/indexes").mkdir(parents=True)
        (loom / "assets/indexes/mc-test.json").write_text("{}")
        client = loom / "mc/minecraft-client.jar"
        client.write_bytes(b"client")
        info = {"id": "mc", "assetIndex": {"id": "test"},
                "downloads": {"client": {"sha1": prod.digest(client, "sha1")}},
                "libraries": [{"name": "test:lib:1"},
                              {"name": "test:lib:1:natives-windows", "downloads": {
                                  "artifact": {"path": native.name, "sha1": prod.digest(native, "sha1")}}}]}
        (loom / "mc/mojang_minecraft_info.json").write_text(json.dumps(info))
        cp, _, _ = prod.classpath(self.root, loader, "mc", self.root)
        self.assertEqual(cp, [loader, replacement, native, client])

    def test_world_fixture_uses_selected_client(self):
        client = self.root / "client.jar"
        for name, version in [("1.21.4", 4189), ("1.21.1", 3955), ("1.21.4", False), ("1.21.4", -1)]:
            with self.subTest(name=name, version=version), zipfile.ZipFile(client, "w") as jar:
                jar.writestr("version.json", json.dumps({"id": name, "world_version": version}))
            if version == 4189:
                self.assertEqual(legacy.world_version(client, "1.21.4"), 4189)
            else:
                with self.assertRaisesRegex(ValueError, "Invalid world version"):
                    legacy.world_version(client, "1.21.4")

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
