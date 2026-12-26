import argparse
from hashlib import sha1, sha256
import io
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import halo_isolated as isolated
import halo_matrix as matrix
import halo_production as prod


class IsolationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        parser = argparse.ArgumentParser()
        matrix.configure(parser)
        self.args = parser.parse_args([])

    def test_runtime_matches_the_game_not_the_render_adapter(self):
        for mc, major in [("1.20.1", 17), ("1.20.4", 17), ("1.20.6", 21), ("1.21.2", 21), ("26.2", 25)]:
            with self.subTest(mc=mc):
                self.assertEqual(major, isolated.game_java(mc))

    def test_default_and_mounted_paths(self):
        self.assertEqual(self.args.runtime, "isolated")
        self.assertEqual(isolated.linux_path(PureWindowsPath(r"F:\game dir\a.jar")), "/mnt/f/game dir/a.jar")
        for path in [r"\\host\drive\file", r"C:file"]:
            with self.assertRaises(ValueError):
                isolated.linux_path(PureWindowsPath(path))

    def test_linux_download_is_pinned_and_respects_offline(self):
        dep = {"path": "lib/1/a.jar", "sha1": sha1(b"good").hexdigest(),
               "url": "https://libraries.minecraft.net/lib/1/a.jar"}
        resolve = isolated.native_library
        with patch.object(isolated, "urlopen") as download:
            with self.assertRaises(FileNotFoundError):
                resolve(self.root, dep, True)
            with self.assertRaises(ValueError):
                resolve(self.root, {**dep, "url": "https://example.com/a.jar"}, False)
            download.assert_not_called()
            download.return_value = io.BytesIO(b"bad")
            with self.assertRaisesRegex(ValueError, "hash"):
                resolve(self.root, dep, False)
            download.return_value = io.BytesIO(b"good")
            jar = resolve(self.root, dep, False)
            self.assertEqual(jar, resolve(self.root, dep, True))
            jar.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Corrupt"):
                resolve(self.root, dep, True)

    def test_fml_jars_are_staged_in_the_guest_by_maven_path_and_hash(self):
        src = self.root / "installed.jar"
        src.write_bytes(b"fixture")
        dest = self.root / "work"
        name = "net/neoforged/test/1/test-1.jar"
        expected = sha256(src.read_bytes()).hexdigest()
        isolated.stage_fml(dest, {name: [src, expected]})
        self.assertEqual((dest / "fml-libraries" / name).read_bytes(), b"fixture")
        for bad in ("../other.jar", "config.json", src.resolve().as_posix(), "net/../other.jar",
                    "net//other.jar", "C:/other.jar", "net/./other.jar", r"net\other.jar"):
            with self.subTest(path=bad), self.assertRaisesRegex(ValueError, "path"):
                isolated.stage_fml(dest, {bad: [src, expected]})
        src.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            isolated.stage_fml(dest, {name: [src, expected]})

    def test_guest_only_runs_inside_namespace(self):
        fake = self.root / "usr/lib/jvm/java-17-openjdk-amd64/bin/java"
        fake.parent.mkdir(parents=True)
        fake.touch()
        jar = self.root / "game.jar"
        jar.touch()
        env = {"PREFIX": str(self.root), "HOME": str(self.root / "profile")}
        args = ["-Dhalo.jar=F:/game instance/mods/candidate.jar", "-cp", "-", "--gameDir", "F:/game instance"]
        command = isolated.guest_command(dict(java=17, args=args, libraries=[jar], timeout=45), self.root, env)
        self.assertEqual(command[:2], ["unshare", "-Urnm"])
        self.assertIn(str(fake), command)
        self.assertIn("-Dhalo.jar=" + str(self.root / "mods/candidate.jar"), command)
        self.assertEqual(str(self.root), command[-1])
        self.assertTrue(Path(command[command.index("-cp") + 1]).is_file())

    def test_no_desktop_fallback_or_silent_pass(self):
        options = ["-cp", "a.jar", "--assetsDir", "assets", "--version", "26.2"]
        def simulate(argv, **kw):
            kw["stdout"].write(log)
            return subprocess.CompletedProcess(argv, 0)
        with patch.object(subprocess, "run", side_effect=simulate) as run:
            for log in [b"HALOTEST PASS", isolated.MARKER.encode()]:
                with self.assertRaises(ValueError):
                    prod.run_client(self.root, options, "java", {}, 30, self.args)
            log = (isolated.MARKER + " :155\nOpenAL initialized on device No Output").encode()
            self.assertEqual(0, prod.run_client(self.root, options, "java", {}, 30, self.args))
            self.assertEqual(3, run.call_count)
            for call in run.call_args_list:
                self.assertNotEqual("java", call.args[0][0])
                if os.name == "nt":
                    self.assertEqual("wsl.exe", call.args[0][0])
                    self.assertEqual(subprocess.CREATE_NO_WINDOW, call.kwargs["creationflags"])
        spec = json.loads((self.root / "isolated.json").read_text(encoding="utf8"))
        self.assertEqual(25, spec["java"])
        self.assertEqual("a.jar", options[1])
