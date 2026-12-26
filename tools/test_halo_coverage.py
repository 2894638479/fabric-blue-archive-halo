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
