import json
import tempfile
import tomllib
import unittest
from pathlib import Path
from string import Template
from unittest.mock import patch

import halo
import halo_status
import kff


class KffTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.props = halo.properties(halo.ROOT / "gradle.properties")
        self.native = {n: t for n, t in self.targets.items() if t["family"] in halo.KFF}

    def test_loader_metadata_and_gate(self):
        for name, t in self.native.items():
            neo = t["loader"] == "neoforge"
            path = halo.ROOT / "src/loaders" / t["loader"] / "resources" / (
                kff.NEO_TOML if neo else kff.FORGE_TOML)
            text = Template(path.read_text(encoding="utf8")).substitute(
                t, version=self.props["mod_version"], core=self.props["kotlinmcui_version"])
            data = tomllib.loads(text)
            with self.subTest(target=name):
                kff.descriptor(data, t, self.props)
                self.assertFalse(t["releaseReady"])
                self.assertFalse(halo.release_enabled({**t, "releaseReady": True, "modMenu": "x"}, self.props))
                dep = next(d for d in data["dependencies"][kff.MOD_ID] if d["modId"] == "kotlinmcui")
                for field, value in [("type" if neo else "mandatory", "optional" if neo else False),
                                     ("versionRange", "*"), ("modId", "kotlinmcuibackend")]:
                    with patch.dict(dep, {field: value}), self.assertRaisesRegex(ValueError, "dependency"):
                        kff.descriptor(data, t, self.props)

    def test_affected_includes_users_of_the_shared_yarn_family(self):
        def selected(path):
            return set(halo.affected(self.targets, [path]))
        self.assertEqual(set(self.native), selected("src/loaders/kff/kotlin/common.kt"))
        self.assertEqual({"forge-1.20.1"}, selected("src/loaders/forge/kotlin/Entry.kt"))
        self.assertEqual(set(self.targets) - set(self.native), selected("src/loaders/fabric/kotlin/ModMenuEntry.kt"))
        for path in ["src/families/fabric-legacy/client/kotlin/ClientBridge.kt",
                     "src/families/fabric-legacy/hooks/entity/java/mixin.java"]:
            self.assertTrue(set(self.native) <= selected(path))

    def test_fabric_coverage_is_not_public_kff_support(self):
        public = {"core": {"minecraft": ["1.20.1", "1.21.1"]}}
        with tempfile.TemporaryDirectory() as tmp, patch("halo_coverage.coverage", return_value=public), \
                patch("halo.properties", return_value=self.props):
            data = halo_status.summary(Path(tmp), self.native, modrinth=["a", "b"])
            for row in data["targets"].values():
                self.assertNotIn("missing", row)
                self.assertEqual(row["cases"], [])
