import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import halo
import native_qa as qa
import release


class NativeReleaseTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.forge = self.targets["forge-1.20.1"]
        self.props = halo.properties(halo.ROOT / "gradle.properties")

    def test_review_is_scoped_and_independent_of_fabric(self):
        spec = self.forge
        props = {"kotlinmcui_version": self.props["kotlinmcui_version"]}
        self.assertTrue(halo.release_enabled(spec, props))
        review = spec["nativeReview"]
        for change in [dict(core="other"), dict(target="fabric-1.20.1@47.4.6"), dict(bundle=""),
                       dict(headless=review["bundle"]), dict(graphics=[review["headless"]]),
                       dict(stores=["invalid"]), dict(graphics="")]:
            self.assertFalse(halo.release_enabled(dict(spec, nativeReview={**review, **change}), props))
        for change in [dict(loaderVersion="47.4.7"), dict(loader="fabric"), dict(nativeReview=None),
                       dict(family="neoforge-yarn"), dict(yarn=""), dict(modMenu="x"), dict(klf="2")]:
            self.assertFalse(halo.release_enabled({**spec, **change}, props))

    def test_manifest_mixed_loaders_and_unapproved_store(self):
        version = self.props["mod_version"]
        data = dict(version=version, type="alpha", platforms=["modrinth", "github"], changelog="test",
                    targets=["forge-1.20.1", "neoforge-1.21.1", "fabric-1.20.1"])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "gradle").mkdir()
            (root / "releases").mkdir()
            for rel in ["gradle/targets.json", "gradle.properties"]:
                (root / rel).write_bytes((halo.ROOT / rel).read_bytes())
            manifest = root / "releases" / (version + ".yml")
            manifest.write_text(json.dumps(data))
            self.assertEqual(data, release.manifest(version, root=root)[0])
            data["platforms"].append("curseforge")
            manifest.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "unreviewed store"):
                release.manifest(version, root=root)

    def test_confirmation_binds_policy_and_exact_candidate(self):
        receipt = dict(targets=["fabric-1.20.1"], sha="1" * 40, files={})
        self.assertEqual("", qa.confirmation(receipt, self.targets))
        receipt["targets"].append("forge-1.20.1")
        check = qa.confirmation(receipt, self.targets)
        self.assertEqual(64, len(check))
        for change in [dict(sha="2" * 40), dict(files={"another.jar": {}})]:
            self.assertNotEqual(check, qa.confirmation({**receipt, **change}, self.targets))
        self.forge["nativeReview"]["graphics"].clear()
        self.assertNotEqual(check, qa.confirmation(receipt, self.targets))

    def test_headless_both_installs_draw_shader_and_each_edit(self):
        t = self.forge
        review = t["nativeReview"]
        self.assertEqual(5 + len(review["graphics"]), len(qa.required(review)))
        with tempfile.TemporaryDirectory() as temp, patch("native_qa.public_install") as public, \
                patch("fml_smoke.verify_result", return_value="PASS"), patch("builtins.print"):
            work = Path(temp)
            cases = []
            public.side_effect = lambda folder, mods, *a: (mods[0], [])
            for i, (mode, pin) in enumerate(sorted(qa.required(review))):
                folder = work / str(i)
                folder.mkdir()
                (folder / "case.json").write_text(json.dumps(dict(mode=mode, loader="forge " + t["loaderVersion"])))
                cases.append(dict(folder=str(i), result="PASS", mods=[pin], pack="", batch="test"))
            qa.check_cases(work, t, cases, {})
            for i in range(len(cases)):
                with self.assertRaisesRegex(ValueError, "Missing native"):
                    qa.check_cases(work, t, cases[:i] + cases[i+1:], {})
            cases[-1]["result"] = "REVIEW"
            with self.assertRaisesRegex(ValueError, "unreviewed native"):
                qa.check_cases(work, t, cases, {})

    def test_public_install_requires_correct_loader_and_runtime_closure(self):
        core, host = b"c", b"h"
        t = self.forge
        review = t["nativeReview"]
        review["headless"] = hashlib.sha256(host).hexdigest()
        def meta(blob, pid, deps, key):
            return dict(id=key, project_id=pid, version_number=review["core"], status="listed",
                        dependencies=[dict(project_id=d, dependency_type="required") for d in deps],
                        loaders=["forge"], game_versions=["1.20.1"],
                        files=[dict(hashes=dict(sha512=hashlib.sha512(blob).hexdigest()))])
        with tempfile.TemporaryDirectory() as temp, patch("halo_coverage.lookup") as lookup:
            root = Path(temp)
            (root / "mods").mkdir()
            files = {"kotlinmcui-" + review["core"] + ".jar": core, "KotlinMCUI-backend-test.jar": host,
                     "KotlinLangForge-test.jar": b"k", "preloading-tricks-test.jar": b"p"}
            for name, blob in files.items():
                (root / "mods" / name).write_bytes(blob)
            provider = meta(b"k", "1vrSzlao", ["FFeAJNCx"], "klf")
            info = [meta(core, qa.CORE, [qa.BACKEND], "core"), meta(host, qa.BACKEND, [qa.CORE, "1vrSzlao"], "h"),
                    provider, meta(b"p", "FFeAJNCx", ["P7dR8mSH"], "IaZWHLw3")]
            lookup.side_effect = info
            cache = {}
            qa.public_install(root, list(files), t, "headless", cache)
            with self.assertRaisesRegex(ValueError, "Missing runtime"):
                qa.public_install(root, list(files)[:-1], t, "headless", cache)
            with patch.dict(info[-1], id="unknown"), self.assertRaisesRegex(ValueError, "Missing runtime"):
                qa.public_install(root, list(files), t, "headless", cache)
            for change in [dict(loaders=["fabric"]), dict(game_versions=["1.21.1"]), dict(status="draft")]:
                with patch.dict(provider, change), self.assertRaisesRegex(ValueError, "Not listed"):
                    qa.public_install(root, list(files), t, "headless", cache)
