import hashlib
import io
import zipfile
from unittest.mock import Mock, patch
import unittest

import halo_coverage as coverage


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.headless = b"standalone"
        self.core = b"core"
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as jar:
            jar.writestr("META-INF/jars/kotlinmcui-1.0.jar", self.core)
        self.bundle = stream.getvalue()
        self.props = dict(kotlinmcui_version="1.0",
                          kotlinmcui_headless_sha256=hashlib.sha256(self.headless).hexdigest(),
                          kotlinmcui_headless_bundle_sha256=hashlib.sha256(self.bundle).hexdigest())
        self.versions = {}
        for key, project in coverage.PROJECTS.items():
            digest = hashlib.sha512(getattr(self, key)).hexdigest()
            self.versions[digest] = dict(project_id=project, version_number="1.0", status="listed",
                                         loaders=["fabric"], id=key, files=[dict(hashes=dict(sha512=digest))],
                                         game_versions=["1.20.1", "26.2"] if key == "core" else ["26.2"])

    def check(self):
        split = Mock()
        bundle = Mock()
        split.read_bytes.return_value = self.headless
        bundle.read_bytes.return_value = self.bundle
        return coverage.coverage(self.props, split, bundle)

    @patch.object(coverage, "lookup")
    def test_only_pinned_hashes_are_queried(self, lookup):
        self.headless = b"other"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.check()
        lookup.assert_not_called()

    def test_nested_core_and_both_hosts_are_checked_independently(self):
        with patch.object(coverage, "lookup", side_effect=self.versions.__getitem__) as lookup:
            result = self.check()
        self.assertEqual(lookup.call_count, 3)
        self.assertIn("1.20.1", result["core"]["minecraft"])
        self.assertNotIn("1.20.1", result["bundle"]["minecraft"])
        self.assertNotIn("1.20.1", result["headless"]["minecraft"])

    def test_public_metadata_must_match(self):
        core = self.versions[hashlib.sha512(self.core).hexdigest()]
        for replacement in [dict(loaders=["forge"]), dict(status="unlisted"), dict(files=[]),
                            dict(project_id="other"), dict(version_number="old")]:
            with self.subTest(change=replacement), patch.object(coverage, "lookup", return_value=core | replacement):
                with self.assertRaisesRegex(ValueError, "metadata"):
                    self.check()

    def test_discovery_does_not_cross_loaders_or_auto_approve(self):
        core = dict(version_number="1.0", loaders=["fabric", "neoforge"], game_versions=["1.21.1", "1.21.4"],
                    id="c", date_published="1")
        targets = {"a": dict(loader="neoforge", minecraft="1.21.1", releaseReady=False),
                   "b": dict(loader="neoforge", minecraft="1.21.4", releaseReady=False),
                   "f": dict(loader="fabric", minecraft="1.21.1", releaseReady=False)}

        def host(key, kind, relation, suffix="headless+neoforge"):
            return dict(id=key, version_number="1.0+host", loaders=["neoforge"], game_versions=["1.21.1"],
                        dependencies=[dict(project_id=coverage.PROJECTS["core"], dependency_type=relation)],
                        files=[dict(primary=True, filename=f"KotlinMCUI-{kind}-1.0+{suffix}.jar")])

        hosts = [host("split", "backend", "required"), host("bundle", "bundle", "embedded"),
                 host("wrong", "bundle", "required"), host("foreign", "bundle", "embedded", "headless+fabric"),
                 host("gui", "bundle", "embedded", "neo+kff+1.21.1")]
        with patch.object(coverage, "listed", side_effect=[[core, dict(core, version_number="1.1", date_published="2")], hosts]):
            result = coverage.discover(targets, "1.0")
        self.assertEqual("1.1", result["latestListed"])
        row = result["targets"]["a"]
        self.assertEqual(([], ["bundle"], ["gui"]), (row["missing"], row["bundle"], row["graphicsBundle"]))
        self.assertFalse(row["releaseReady"])
        for name in ("b", "f"):
            self.assertEqual(["headless", "bundle"], result["targets"][name]["missing"])
