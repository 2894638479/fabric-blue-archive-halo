import json
import os
import unittest
from unittest.mock import patch

import distribution as dist
import release


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.receipt = dict(platforms=["modrinth", "curseforge", "github"], version="1.2.3-alpha.1",
                            sha="a" * 40, type="alpha", targets=["fabric-26.2", "fabric-1.20.1"])
        self.records, self.statuses, self.tags = [], {}, []
        mock = patch.object(dist, "api", self.api)
        mock.start()
        self.addCleanup(mock.stop)

    def api(self, path, data=None):
        if path.startswith("git/matching-refs/"):
            return self.tags
        if path.startswith("deployments?"):
            self.assertEqual(path, "deployments?environment=halo-v1.2.3-alpha.1&per_page=100")
            return self.records.copy()
        if path == "deployments":
            self.assertFalse(data["auto_merge"])
            key = len(self.records) + 1
            row = {**data, "sha": data["ref"], "id": key}
            self.records.append(row)
            self.statuses[key] = []
            return row
        key = int(path.split("/")[1])
        if data is None:
            return self.statuses[key]
        self.assertFalse(data["auto_inactive"])
        self.statuses[key].append(data)
        return data

    def claim(self, store="modrinth", target="fabric-26.2", run="37", artifact="55"):
        return dist.claim(self.receipt, run, artifact, store, target)

    def tag(self):
        self.tags.append({"ref": "refs/tags/v1.2.3-alpha.1", "object": {"type": "commit", "sha": "a" * 40}})

    def test_subset_is_explicit_and_never_mutates_the_review(self):
        with patch.object(release, "manifest", return_value=(self.receipt, {})):
            def plan(selection):
                return release.publication_plan(self.receipt["version"], selection)["platforms"]
            self.assertEqual(plan("github, modrinth"), ["modrinth", "github"])
            self.assertEqual(plan("curseforge"), ["curseforge"])
            self.assertEqual(plan("all"), ["modrinth", "curseforge", "github"])
            self.receipt["platforms"].remove("modrinth")
            for text in ["", "github,", "github, github", "modrinth", "all,github", "new"]:
                with self.subTest(text=text), self.assertRaisesRegex(ValueError, "channels"):
                    plan(text)
        for store, target in [("modrinth", "fabric-26.2"), ("github", "fabric-26.2"),
                              ("curseforge", ""), ("curseforge", "fabric-1.21.1")]:
            with self.subTest(store=store, target=target), self.assertRaises(ValueError):
                self.claim(store, target)
        self.assertEqual([], self.records)

    def test_stores_and_github_are_independent_and_resumable(self):
        first = self.claim()
        github = self.claim("github", "")
        self.tag()
        second = self.claim(target="fabric-1.20.1")
        dist.success(github)
        dist.success(first)
        self.assertIsNone(self.claim("github", ""))
        self.assertIsNone(self.claim())
        self.assertEqual(4, self.claim("curseforge"))
        with self.assertRaisesRegex(ValueError, f"Deployment {second}"):
            self.claim(target="fabric-1.20.1")
        self.assertEqual(4, len(self.records))

    def test_supplement_preserves_prior_success_and_requires_a_published_tag(self):
        def supplement(preview=True):
            return dist.claim(self.receipt, 37, 55, "curseforge", "fabric-26.2",
                              supplement=True, preview=preview)

        with self.assertRaisesRegex(ValueError, "successful GitHub"):
            supplement()
        github = self.claim("github", "")
        self.tag()
        with self.assertRaisesRegex(ValueError, "successful GitHub"):
            supplement()
        dist.success(github)
        self.tags[0]["object"]["sha"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "Tag conflicts"):
            supplement()
        self.tags[0]["object"]["sha"] = self.receipt["sha"]
        self.assertIsNone(supplement())
        self.assertEqual(1, len(self.records))
        key = supplement(False)
        self.assertEqual(2, key)
        with self.assertRaisesRegex(ValueError, "confirmed outcome"):
            supplement()
        dist.success(key)
        self.assertIsNone(supplement(False))
        self.assertEqual(2, len(self.records))
        self.tags.clear()
        with self.assertRaisesRegex(ValueError, "missing its tag"):
            supplement()

    def test_upload_timeout_requires_audited_resolution(self):
        first = self.claim()
        for outcome in [[], [{"state": "failure"}], [{"state": "inactive"}],
                        [{"state": "error", "description": "verified-absent:2"}]]:
            self.statuses[first] = outcome
            with self.assertRaisesRegex(ValueError, "no confirmed outcome"):
                self.claim()
        self.statuses[first].append({"state": "error", "description": "verified-absent:1"})
        dist.success(self.claim())
        self.assertIsNone(self.claim())
        self.assertEqual(2, len(self.records))

    def test_same_version_cannot_change_artifact_run_or_commit(self):
        self.claim()
        for kwargs in ({"artifact": "56"}, {"run": "42"}):
            with self.assertRaisesRegex(ValueError, "different candidate"):
                self.claim("curseforge", **kwargs)
        self.receipt["sha"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "different candidate"):
            self.claim("github", "")

    def test_unknown_changed_or_missing_tag_cannot_be_reused(self):
        self.tag()
        with self.assertRaisesRegex(ValueError, "Tag conflicts"):
            self.claim()
        self.tags.clear()
        github = self.claim("github", "")
        self.tag()
        dist.success(github)
        self.tags[0]["object"]["sha"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "Tag conflicts"):
            self.claim()
        self.tags.clear()
        with self.assertRaisesRegex(ValueError, "missing its tag"):
            self.claim()

    def test_release_jobs_are_guarded_by_their_own_reservations(self):
        workflow = release.ROOT / ".github/workflows/build.yml"
        jobs = release.yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
        for name in ("publish", "github"):
            job = jobs[name]
            self.assertEqual(job["needs"], "plan")
            self.assertEqual(job["permissions"]["deployments"], "write")
            steps = job["steps"]
            reserve, upload, done = steps[-3:]
            self.assertIn("./.github/actions/verified-candidate", [s.get("uses") for s in steps[:-3]])
            self.assertEqual(reserve["id"], "claim")
            self.assertEqual(reserve["run"], "python tools/distribution.py claim")
            self.assertIn("distribution.py success", done["run"])
            for step in (upload, done):
                self.assertEqual(step["if"], "steps.claim.outputs.deployment != ''")
        self.assertNotIn("deployments", jobs["candidate"].get("permissions", {}))


class GitHubApiTests(unittest.TestCase):
    @patch.dict(os.environ, GITHUB_REPOSITORY="example/project")
    @patch.object(dist.subprocess, "run")
    def test_paginated_reads_and_single_post(self, run):
        run.return_value.stdout = json.dumps([[1], [2]])
        self.assertEqual([1, 2], dist.api("deployments"))
        self.assertIn("--paginate", run.call_args.args[0])
        run.return_value.stdout = json.dumps({"id": 2})
        self.assertEqual(2, dist.api("deployments", {"ref": "sha"})["id"])
        self.assertNotIn("--paginate", run.call_args.args[0])
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), {"ref": "sha"})
        run.return_value.stdout = "[]"
        with self.assertRaises(ValueError):
            dist.api("deployments")
