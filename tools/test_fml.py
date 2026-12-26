import io
import json
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from string import Template
from unittest.mock import patch

import halo
import halo_status
import fml
import fml_smoke


class FmlTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.props = halo.properties(halo.ROOT / "gradle.properties")
        self.native = {n: t for n, t in self.targets.items() if t["family"] in halo.FML}

    def test_loader_metadata_and_gate(self):
        for name, t in self.native.items():
            neo = t["loader"] == "neoforge"
            path = halo.ROOT / "src/loaders" / t["loader"] / "resources" / (
                fml.NEO_TOML if neo else fml.FORGE_TOML)
            text = Template(path.read_text(encoding="utf8")).substitute(
                t, version=self.props["mod_version"], core=self.props["kotlinmcui_version"])
            data = tomllib.loads(text)
            with self.subTest(target=name):
                fml.descriptor(data, t, self.props)
                self.assertEqual("4" if neo else "47", t["fmlMajor"])
                for value in ("kotlinforforge", "klf"):
                    with patch.dict(data, modLoader=value), self.assertRaisesRegex(ValueError, "JavaFML"):
                        fml.descriptor(data, t, self.props)
                self.assertFalse(t["releaseReady"])
                self.assertFalse(halo.release_enabled({**t, "releaseReady": True, "modMenu": "x"}, self.props))
                dep = next(d for d in data["dependencies"][fml.MOD_ID] if d["modId"] == "kotlinmcui")
                for field, value in [("type" if neo else "mandatory", "optional" if neo else False),
                                     ("versionRange", "*"), ("modId", "kotlinmcuibackend")]:
                    with patch.dict(dep, {field: value}), self.assertRaisesRegex(ValueError, "dependency"):
                        fml.descriptor(data, t, self.props)

    def test_no_provider_linkage_or_shaded_runtime(self):
        for neo in (True, False):
            for name, body in [(halo.PACKAGE + "/Client.class", b"thedarkcolour/kotlinforforge/forge/Example"),
                               (halo.PACKAGE + "/Client.class", b"dev/nyon/klf/Example"),
                               ("kotlin/Unit.class", b"")]:
                with self.subTest(neo=neo, name=name, body=body), zipfile.ZipFile(io.BytesIO(), "w") as jar:
                    jar.writestr(name, body)
                    with self.assertRaisesRegex(ValueError, "foreign loader|bundled class"):
                        fml.check_classes(jar, neo)

    def test_no_build_provider(self):
        build = (halo.ROOT / "gradle/halo-fml.gradle").read_text(encoding="utf8").lower()
        for provider in ("thedarkcolour", "kotlinforforge", "kotlinlangforge", "dev.nyon"):
            self.assertNotIn(provider, build)

    def test_production_profile_ids(self):
        self.assertEqual("forge-1.20.1-47.4.6", fml_smoke.profile_id(self.native["forge-1.20.1"]))
        self.assertEqual("neoforge-21.1.219", fml_smoke.profile_id(self.native["neoforge-1.21.1"]))

    def test_isolation_and_round_trip_evidence(self):
        log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
               "FMLPROBE GuiEntry count=1\nFMLPROBE nativeMenu=false\n"
               "FMLPROBE saved/reloaded HUD restored\nFMLPROBE PASS headless\n")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "screenshots").mkdir()
            for name in ("beacon.png", "player.png"):
                (folder / "screenshots" / name).touch()
            (folder / "config").mkdir()
            path = folder / "config" / fml_smoke.CONFIG
            cfg = json.loads((halo.ROOT / "src/clientTest/config" / fml_smoke.CONFIG).read_bytes())
            cfg["special"].pop("clientCache")
            path.write_text(json.dumps(cfg), encoding="utf8")
            result = folder / "run.log"
            result.write_text(log, encoding="utf8")
            fml_smoke.verify_result(folder, "headless", 0)
            for mode, code, text in [("headless", 1, log), ("full", 0, log), ("headless", 0, log + "FMLPROBE FAIL"),
                                     ("headless", 0, log.replace("No Output", "Other"))]:
                result.write_text(text, encoding="utf8")
                with self.assertRaisesRegex(ValueError, "Native client failed"):
                    fml_smoke.verify_result(folder, mode, code)
            result.write_text(log, encoding="utf8")
            cfg["levels"]["1"].pop()
            path.write_text(json.dumps(cfg), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "round trip"):
                fml_smoke.verify_result(folder, "headless", 0)

    def test_affected_includes_users_of_the_shared_yarn_family(self):
        def selected(path):
            return set(halo.affected(self.targets, [path]))
        self.assertEqual(set(self.native), selected("src/loaders/fml/kotlin/common.kt"))
        self.assertEqual({"forge-1.20.1"}, selected("src/loaders/forge/kotlin/Entry.kt"))
        self.assertEqual(set(self.targets) - set(self.native), selected("src/loaders/fabric/kotlin/ModMenuEntry.kt"))
        for path in ["src/families/fabric-legacy/client/kotlin/ClientBridge.kt",
                     "src/families/fabric-legacy/hooks/entity/java/mixin.java"]:
            self.assertTrue(set(self.native) <= selected(path))

    def test_fabric_coverage_is_not_public_fml_support(self):
        public = {"core": {"minecraft": ["1.20.1", "1.21.1"]}}
        with tempfile.TemporaryDirectory() as tmp, patch("halo_coverage.coverage", return_value=public), \
                patch("halo.properties", return_value=self.props):
            data = halo_status.summary(Path(tmp), self.native, modrinth=["a", "b"])
            for row in data["targets"].values():
                self.assertNotIn("missing", row)
                self.assertEqual(row["cases"], [])
