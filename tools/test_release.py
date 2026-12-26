import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import halo
import release
import widener


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "gradle").mkdir()
        (self.root / "releases").mkdir()
        self.widener = self.root / "src/adapters/26.2/main/resources/bahalo.accesswidener"
        self.widener.parent.mkdir(parents=True)
        self.official = b"accessWidener v2 official\naccessible class net/minecraft/client/Test\n"
        self.widener.write_bytes(self.official)
        (self.root / "gradle.properties").write_text(
            "mod_version=1.2.3-alpha.1\nkotlinmcui_version=1.0.0-alpha.35.1\n"
            "kotlinmcui_headless_reviewed_core=1.0.0-alpha.35.1\nkotlinmcui_headless_minecraft=26.2,1.20.1\n"
            f"kotlinmcui_headless_sha256={'a'*64}\nkotlinmcui_headless_bundle_sha256={'b'*64}\n", encoding="utf-8")
        self.targets = {"fabric-26.2": {"minecraft": "26.2", "loader": "fabric", "adapter": "26.2",
                                        "family": "fabric-modern", "modMenu": "20.0.1", "backend": "1.0.0-alpha.35.1", "releaseReady": True}}
        (self.root / "gradle/targets.json").write_text(json.dumps(self.targets), encoding="utf-8")
        self.manifest = {"version": "1.2.3-alpha.1", "type": "alpha", "targets": list(self.targets), "platforms": ["github"], "changelog": "- update\n- fix\n"}
        (self.root / "releases/1.2.3-alpha.1.yml").write_text(
            "version: 1.2.3-alpha.1\ntype: alpha\ntargets: [fabric-26.2]\nplatforms: [github]\nchangelog: |\n  - update\n  - fix\n", encoding="utf-8")
        self.patch_root = patch.object(release, "ROOT", self.root)
        self.patch_root.start()

    def tearDown(self):
        self.patch_root.stop()
        self.temp.cleanup()

    def jar(self, path, *, target="fabric-26.2", aw=None, namespace=None, with_ui=True, **extra_dependencies):
        path.parent.mkdir(parents=True, exist_ok=True)
        spec = self.targets[target]
        mc = spec["minecraft"]
        if namespace is None:
            namespace = "intermediary" if spec["family"] == "fabric-legacy" else "official"
        meta = {
            "id": release.MOD_ID, "version": f"{self.manifest['version']}+{mc}+fabric",
            "environment": "client", "accessWidener": "bahalo.accesswidener",
            "mixins": ["blue-archive-halo-client.mixin.json"],
            "depends": {"minecraft": mc, "fabric-api": "*", "fabricloader": "*", "java": "*",
                        "fabric-language-kotlin": "*", "kotlinmcui": "1.0.0-alpha.35.1", **extra_dependencies},
            "entrypoints": {key: [{"value": "io.github.u2894638479.bahalo." + cls, "adapter": "kotlin"}]
                            for key, cls in [("client", "Entry"), ("modmenu", "ModMenuEntry")]},
            "suggests": {"modmenu": "*"},
        }
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("fabric.mod.json", json.dumps(meta))
            zf.writestr("META-INF/MANIFEST.MF", f"Manifest-Version: 1.0\r\nFabric-Minecraft-Version: {mc}\r\n"
                        f"Fabric-Mapping-Namespace: {namespace}\r\n\r\n")
            zf.writestr("bahalo.accesswidener", self.official if aw is None else aw)
            zf.writestr("blue-archive-halo-client.mixin.json", '{"package":"mix","client":["M"]}')
            if with_ui:
                zf.writestr(halo.UI_MARKER, "io.github.u2894638479.bahalo.GuiEntry client\n")
                for entry in ("GuiEntry", "ModMenuEntry"):
                    zf.writestr(f"{halo.PACKAGE}/{entry}.class", b"test")
            for entry in ["assets/blue-archive-halo/lang/zh_cn.json",
                          "mix/M.class", f"{halo.PACKAGE}/Entry.class", f"{halo.PACKAGE}/config/RingShare.class"]:
                zf.writestr(entry, b"test")

    def legacy(self):
        key = "fabric-1.20.1"
        spec = self.targets[key] = {
            "minecraft": "1.20.1", "loader": "fabric", "adapter": "1.20.1", "modMenu": "20.0.1", "backend": "1.0.0-alpha.35.1",
            "family": "fabric-legacy", "releaseReady": True, "yarn": "1.20.1+build.10",
        }
        named = b"accessWidener v2 named\naccessible method net/minecraft/Beacon renderBeam (FJII[F)V\n"
        mapped = b"accessWidener v2 intermediary\naccessible method net/minecraft/class_822 method_3543 (FJII[F)V\n"
        src = widener.source_path(self.root, spec)
        src.parent.mkdir(parents=True)
        src.write_bytes(named)
        return key, spec, named, mapped, src

    def test_legacy_alone_or_with_modern(self):
        key, spec, named, mapped, src = self.legacy()
        version, sha = self.manifest["version"], "e" * 40
        registry = self.root / "gradle/targets.json"
        manifest = self.root / "releases" / f"{version}.yml"
        manifest.write_text(json.dumps({**self.manifest, "targets": [key]}), encoding="utf-8")
        registry.write_text(json.dumps(self.targets), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not enabled for release"):
            release.manifest(version)
        spec["widenerSha256"] = widener.fingerprint(spec, widener.rows(named, "named"), widener.rows(mapped, "intermediary"))
        registry.write_text(json.dumps(self.targets), encoding="utf-8")
        source = self.root / "input"
        jar = source / key / "libs" / release.artifact_name(version, spec)
        self.jar(jar, target=key, aw=mapped)
        self.jar(source / "fabric-26.2/libs" / release.artifact_name(version, self.targets["fabric-26.2"]))
        for keys in [[key], list(self.targets)]:
            output = self.root / f"bundle-{len(keys)}"
            manifest.write_text(json.dumps({**self.manifest, "targets": keys}), encoding="utf-8")
            release.bundle(version, sha, source, output)
            release.verify(version, sha, output)
            self.assertEqual({release.artifact_name(version, self.targets[k]) for k in keys},
                             {p.name for p in output.glob("*.jar")})
            self.assertEqual(jar.read_bytes(), (output / jar.name).read_bytes())

        for aw, namespace, message in [
            (named, "named", "Fabric-Mapping-Namespace"),
            (named, None, "v2 intermediary"),
            (named.replace(b"named", b"intermediary"), None, "fingerprint"),
            (mapped.replace(b"FJII[F", b"FJIII"), None, "fingerprint"),
            (mapped + b"accessible class net/minecraft/class_123\n", None, "rules differ"),
        ]:
            with self.subTest(aw=aw, namespace=namespace), self.assertRaisesRegex(ValueError, message):
                self.jar(jar, target=key, aw=aw, namespace=namespace)
                release.inspect_jar(jar, version, spec)
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            release.inspect_jar(output / jar.name, version, {**spec, "yarn": "1.20.1+build.9"})
        src.write_bytes(named.replace(b"renderBeam", b"render"))
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            release.verify(version, sha, output)

    def test_obsolete_render_only_approval_is_rejected(self):
        path = self.root / "releases/1.2.3-alpha.1.yml"
        path.write_text(json.dumps({**self.manifest, "renderOnly": ["fabric-26.2"]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "expected version"):
            release.manifest(self.manifest["version"])

    def test_missing_page_or_invalid_dependency_cannot_ship(self):
        path = self.root / "test.jar"
        self.jar(path, with_ui=False)
        spec = self.targets["fabric-26.2"]
        with self.assertRaisesRegex(ValueError, "GUI entry"):
            release.inspect_jar(path, self.manifest["version"], spec)
        for change in [{"backend": None}, {"modMenu": ""}]:
            self.assertFalse(halo.release_enabled({**spec, **change}, halo.properties(self.root / "gradle.properties")))

    def test_headless_only_release_requires_current_review(self):
        del self.targets["fabric-26.2"]["backend"]
        (self.root / "gradle/targets.json").write_text(json.dumps(self.targets), encoding="utf-8")
        version = self.manifest["version"]
        self.assertEqual(release.manifest(version)[0], self.manifest)
        path = self.root / "gradle.properties"
        original = halo.properties(path)
        for key, value in [("kotlinmcui_headless_reviewed_core", "old"), ("kotlinmcui_version", "new"),
                           ("kotlinmcui_headless_minecraft", "26.20,1.20.1"), ("kotlinmcui_headless_sha256", ""),
                           ("kotlinmcui_headless_bundle_sha256", "a" * 64)]:
            with self.subTest(key=key):
                props = {**original, key: value}
                path.write_text("".join(f"{k}={v}\n" for k, v in props.items()), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "not enabled"):
                    release.manifest(version)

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

    def test_reject_build_only_target(self):
        config = self.targets["fabric-26.2"]
        for flags in [{}, {"releaseReady": False}, {"releaseReady": "true"},
                      {"releaseReady": True, "family": "fabric-legacy"}]:
            with self.subTest(flags=flags), self.assertRaisesRegex(ValueError, "not enabled for release"):
                record = {k: v for k, v in config.items() if k != "releaseReady"}
                (self.root / "gradle/targets.json").write_text(
                    json.dumps({"fabric-26.2": {**record, **flags}}), encoding="utf-8")
                release.manifest(self.manifest["version"])

    def test_core_is_pinned_and_only_core_may_be_required(self):
        path = self.root / "test.jar"
        for extra in [{"kotlinmcui": "*"}, {"kotlinmcui": "1.0.0-alpha.32"},
                      {"modmenu": "*"}, {"kotlinmcuibackend": "*"}]:
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "required dependencies"):
                self.jar(path, **extra)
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
