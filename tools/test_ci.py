import os
import subprocess
import unittest
from unittest.mock import patch

import halo


FAILURE = (b"Plugin [id: 'org.jetbrains.kotlin.jvm', version: '2.4.0', "
           b"artifact: 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.0'] was not found in any of the following sources:\n"
           b"- Plugin Repositories (could not resolve plugin artifact 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.4.0')")


class PluginResolutionTests(unittest.TestCase):
    def test_marker_and_module_failures_only(self):
        self.assertTrue(halo.kotlin_plugin_failure(FAILURE))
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

    def test_retry_only_once_in_online_ci_build(self):
        self.run_build(FAILURE, b"")
        self.run_build(FAILURE, FAILURE)
        self.run_build(FAILURE, offline=True)
        self.run_build(FAILURE, actions="false")
        self.run_build(FAILURE, task="prepareHaloProduction")
        self.run_build(b"compilation error")
