from fnmatch import fnmatchcase
import json
import os
import subprocess
import unittest
from unittest.mock import patch

import yaml

import halo


FAILURE = (b"Plugin [id: 'org.jetbrains.kotlin.jvm', version: '2.4.0', "
           b"artifact: 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.0'] was not found in any of the following sources:\n"
           b"- Plugin Repositories (could not resolve plugin artifact 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.0')")


RATE_LIMIT = (b"A problem occurred configuring root project 'halo-forge'.\n"
              b"> Could not resolve all artifacts for configuration 'classpath'.\n"
              b"   > Could not GET 'https://repo.maven.apache.org/maven2/group/name/1/name-1.pom'. "
              b"Received status code 429 from server: Too Many Requests")


class PluginResolutionTests(unittest.TestCase):
    def test_plugin_cache_cannot_be_a_candidate_input(self):
        jobs = yaml.safe_load((halo.ROOT / ".github/workflows/build.yml").read_bytes())["jobs"]
        cache = next(s for s in jobs["plan"]["steps"] if s.get("id") == "plugins")["with"]["name"]
        restore = next(s for s in jobs["build"]["steps"] if "download-artifact" in s.get("uses", ""))
        self.assertEqual(cache, restore["with"]["name"])
        download = next(s for s in jobs["candidate"]["steps"] if "download-artifact" in s.get("uses", ""))
        pattern = download["with"]["pattern"]
        targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.assertFalse(fnmatchcase(cache, pattern))
        self.assertTrue(all(fnmatchcase(name, pattern) for name in targets))

    def test_warmup_and_parallel_limit_apply_only_to_builds(self):
        jobs = yaml.safe_load((halo.ROOT / ".github/workflows/build.yml").read_bytes())["jobs"]
        step = next(s for s in jobs["plan"]["steps"] if s.get("id") == "warm")
        self.assertIn("warmLoomMetadata", step["run"])
        self.assertEqual(step["env"]["HALO_CI_TARGETS"], jobs["plan"]["outputs"]["targets"])
        self.assertEqual(jobs["build"]["strategy"]["matrix"]["target"],
                         "${{ fromJSON(needs.plan.outputs.targets) }}")
        self.assertEqual("inputs.mode != 'publish'", step["if"])
        self.assertEqual(12, jobs["build"]["strategy"]["max-parallel"])

    def test_marker_and_module_failures_only(self):
        self.assertTrue(halo.kotlin_plugin_failure(FAILURE))
        pinned = FAILURE.replace(b", version: '2.4.0'", b"")
        self.assertTrue(halo.kotlin_plugin_failure(pinned))
        marker = FAILURE.replace(b", artifact: 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.0'", b"")
        self.assertTrue(halo.kotlin_plugin_failure(marker.replace(b"kotlin.jvm", b"kotlin.plugin.serialization")))
        for output in [b"unresolved reference", FAILURE.replace(b"kotlin.jvm", b"other"),
                       b"> Task :compileKotlin FAILED\n" + FAILURE, FAILURE + b"\nExecution failed for task"]:
            self.assertFalse(halo.kotlin_plugin_failure(output))

    def run_build(self, *outputs, task="build", offline=False, actions="true"):
        results = [subprocess.CompletedProcess(["gradle"], int(bool(out)), out) for out in outputs]
        with patch.dict(os.environ, GITHUB_ACTIONS=actions), patch("halo.time.sleep") as wait, \
                patch("halo.sys.stdout"), patch("halo.subprocess.run", side_effect=results) as run:
            def build():
                halo.gradle(halo.ROOT, "fabric-1.20.6", dict(family="fabric-legacy"), task, offline)
            if outputs[-1]:
                with self.assertRaises(subprocess.CalledProcessError):
                    build()
            else:
                build()
            self.assertEqual(len(outputs), run.call_count)
            self.assertEqual(len(outputs) - 1, wait.call_count)
            self.assertNotIn("--info", run.call_args_list[0].args[0])
            if len(outputs) > 1:
                self.assertIn("--info", run.call_args_list[1].args[0])

    def test_central_throttling_during_configuration(self):
        self.assertTrue(halo.central_rate_limit(RATE_LIMIT))
        fabric = RATE_LIMIT.replace(b"artifacts", b"files").replace(b"GET", b"HEAD")
        self.assertTrue(halo.central_rate_limit(fabric.replace(b"\n", b"\r\n")))
        for bad in (b"> Task :compileKotlin FAILED\n" + RATE_LIMIT, b"Execution failed for task " + RATE_LIMIT,
                    RATE_LIMIT.replace(b"429", b"404"), RATE_LIMIT.replace(b"429", b"500"),
                    RATE_LIMIT.replace(b"repo.maven.apache.org", b"another.repo"),
                    RATE_LIMIT.replace(b"GET", b"PUT"), RATE_LIMIT.split(b"\n")[-1]):
            with self.subTest(bad=bad):
                self.assertFalse(halo.central_rate_limit(bad))
                self.run_build(bad)
        self.run_build(fabric, b"")
        self.run_build(RATE_LIMIT.replace(b"artifacts", b"dependencies"), b"")
        self.run_build(RATE_LIMIT, RATE_LIMIT)
        self.run_build(FAILURE, RATE_LIMIT)
        self.run_build(RATE_LIMIT, b"compilation failed")
        self.run_build(RATE_LIMIT, actions="false")
        self.run_build(RATE_LIMIT, offline=True)
        self.run_build(RATE_LIMIT, task="prepareHaloProduction")

    def test_central_throttling_while_resolving_the_compile_classpath(self):
        get = RATE_LIMIT.splitlines()[-1]
        lazy = (b"> Task :classes\n"
                b"> Task :compileClientKotlin FAILED\n\n"
                b"FAILURE: Build failed with an exception.\n\n"
                b"* What went wrong:\n"
                b"Execution failed for task ':compileClientKotlin' (registered by plugin 'org.jetbrains.kotlin.jvm').\n"
                b"> Could not resolve all files for configuration ':clientCompileClasspath'.\n"
                b"   > Could not resolve com.github.oshi:oshi-parent:6.4.5.\n" + get + b"\n* Try:\n")
        self.run_build(lazy, b"")
        self.run_build(lazy.replace(b"\n", b"\r\n"), lazy)
        self.run_build(lazy.replace(b"compileClientKotlin", b"compileJava").replace(
            b"clientCompileClasspath", b"compileClasspath"), b"")
        self.run_build(lazy, b"compilation failed")
        self.run_build(lazy, offline=True)
        self.run_build(lazy, actions="false")
        self.run_build(lazy, task="prepareHaloProduction")
        for bad in (lazy.replace(b"clientCompileClasspath", b"testCompileClasspath"),
                    lazy.replace(b"compileClientKotlin", b"test"),
                    lazy.replace(b"compileClientKotlin FAILED", b"compileClientJava FAILED"),
                    lazy.replace(b"429", b"403"), lazy.replace(b"repo.maven.apache.org", b"another.repo"),
                    lazy.replace(get, get + b"\n" + get.replace(b"429", b"503")),
                    lazy.replace(b"resolve all files", b"compile source files"),
                    lazy.replace(get, b"") + get, b"> Task :test FAILED\n" + lazy):
            with self.subTest(bad=bad):
                self.assertFalse(halo.central_rate_limit(bad))
                self.run_build(bad)

    def test_retry_only_once_in_online_ci_build(self):
        self.run_build(FAILURE, b"")
        self.run_build(FAILURE, FAILURE)
        self.run_build(FAILURE, offline=True)
        self.run_build(FAILURE, actions="false")
        self.run_build(FAILURE, task="prepareHaloProduction")
        self.run_build(b"compilation error")
