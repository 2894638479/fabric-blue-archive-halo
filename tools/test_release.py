import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "gradle").mkdir()
        (self.root / "releases").mkdir()
        self.widener = self.root / "src/adapters/26.2/main/resources/bahalo.accesswidener"
        self.widener.parent.mkdir(parents=True)
        self.widener.write_bytes(b"test")
        (self.root / "gradle.properties").write_text("mod_version=1.2.3-alpha.1\n", encoding="utf-8")
        self.targets = {"fabric-26.2": {"minecraft": "26.2", "loader": "fabric", "adapter": "26.2"}}
        (self.root / "gradle/targets.json").write_text(json.dumps(self.targets), encoding="utf-8")
        self.manifest = {"version": "1.2.3-alpha.1", "type": "alpha", "targets": list(self.targets), "platforms": ["github"], "changelog": "- update\n- fix\n"}
        (self.root / "releases/1.2.3-alpha.1.yml").write_text(
            "version: 1.2.3-alpha.1\ntype: alpha\ntargets: [fabric-26.2]\nplatforms: [github]\nchangelog: |\n  - update\n  - fix\n", encoding="utf-8")
        self.patch_root = patch.object(release, "ROOT", self.root)
        self.patch_root.start()

    def tearDown(self):
        self.patch_root.stop()
        self.temp.cleanup()

    def jar(self, path, **extra_dependencies):
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {"id": release.MOD_ID, "version": self.manifest["version"] + "+26.2+fabric", "depends": {"minecraft": "26.2", "fabric-api": "*", "fabricloader": "*", "java": ">=25", "fabric-language-kotlin": "*", **extra_dependencies}, "suggests": {"modmenu": "*"}}
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("fabric.mod.json", json.dumps(meta))
            for entry in ["bahalo.accesswidener", "blue-archive-halo-client.mixin.json",
                          "io/github/u2894638479/bahalo/Entry.class"]:
                zf.writestr(entry, b"test")

    def test_plan_bundle_verify(self):
        source = self.root / "input"
        name = release.artifact_name(self.manifest["version"], self.targets["fabric-26.2"])
        artifact = source / "fabric-26.2/libs" / name
        self.jar(artifact)
        output = self.root / "bundle"
        sha = "a" * 40
        release.bundle(self.manifest["version"], sha, source, output)
        release.verify(self.manifest["version"], sha, output)
        payload = json.loads((output / "release.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), payload["files"][name]["sha256"])
        with self.assertRaises(ValueError):
            release.verify(self.manifest["version"], "b" * 40, output)
        with self.assertRaises(ValueError):
            release.bundle(self.manifest["version"], sha, source, output)
        (output / "extra").write_text("bad", encoding="utf-8")
        with self.assertRaises(ValueError):
            release.verify(self.manifest["version"], sha, output)

    def test_reject_duplicate_yaml_key(self):
        (self.root / "releases/1.2.3-alpha.1.yml").write_text("version: 1.2.3-alpha.1\nversion: evil\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            release.manifest(self.manifest["version"])

    def test_reject_required_optional_dependency(self):
        path = self.root / "test.jar"
        self.jar(path, kotlinmcui="*")
        with self.assertRaisesRegex(ValueError, "required dependencies"):
            release.inspect_jar(path, self.manifest["version"], self.targets["fabric-26.2"])

    def test_tampering_and_test_mod(self):
        source, output = self.root / "input", self.root / "bundle"
        version, sha = self.manifest["version"], "c" * 40
        name = release.artifact_name(version, self.targets["fabric-26.2"])
        self.jar(source / "fabric-26.2/libs" / name)
        release.bundle(version, sha, source, output)
        for entry, error in [("changed", "hashes"), ("test/HaloTest.class", "test classes")]:
            with zipfile.ZipFile(output / name, "a") as zf:
                zf.writestr(entry, b"x")
            with self.assertRaisesRegex(ValueError, error):
                release.verify(version, sha, output)

    def test_wrong_adapter_or_minecraft(self):
        jar = self.root / "test.jar"
        self.jar(jar)
        config = self.targets["fabric-26.2"]
        with self.assertRaisesRegex(ValueError, "id/version"):
            release.inspect_jar(jar, self.manifest["version"], {**config, "minecraft": "26.1"})
        self.widener.write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "wrong render adapter"):
            release.inspect_jar(jar, self.manifest["version"], config)

    def test_invalid_manifest(self):
        version = self.manifest["version"]
        path = self.root / "releases" / f"{version}.yml"
        for field, value in [("targets", ["unknown"]), ("targets", []), ("platforms", ["other"]),
                             ("targets", ["fabric-26.2"] * 2), ("changelog", " "), ("type", "stable")]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                path.write_text(json.dumps({**self.manifest, field: value}), encoding="utf-8")
                release.manifest(version)


if __name__ == "__main__":
    unittest.main()
