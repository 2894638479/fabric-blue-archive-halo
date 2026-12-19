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
            "mod_version=1.2.3-alpha.1\nkotlinmcui_alpha32=1.0.0-alpha.32\n", encoding="utf-8")
        self.targets = {"fabric-26.2": {"minecraft": "26.2", "loader": "fabric", "adapter": "26.2",
                                        "family": "fabric-modern", "uiAdapter": "alpha32", "releaseReady": True}}
        (self.root / "gradle/targets.json").write_text(json.dumps(self.targets), encoding="utf-8")
        self.manifest = {"version": "1.2.3-alpha.1", "type": "alpha", "targets": list(self.targets), "platforms": ["github"], "changelog": "- update\n- fix\n"}
        (self.root / "releases/1.2.3-alpha.1.yml").write_text(
            "version: 1.2.3-alpha.1\ntype: alpha\ntargets: [fabric-26.2]\nplatforms: [github]\nchangelog: |\n  - update\n  - fix\n", encoding="utf-8")
        self.patch_root = patch.object(release, "ROOT", self.root)
        self.patch_root.start()

    def tearDown(self):
        self.patch_root.stop()
        self.temp.cleanup()

    def jar(self, path, *, target="fabric-26.2", aw=None, namespace=None, with_ui=None, **extra_dependencies):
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
                        "fabric-language-kotlin": "*", **extra_dependencies},
            "entrypoints": {"modmenu": ["test.ModMenuEntry"]},
            "breaks": {"kotlinmcui": "<1.0.0-alpha.32"},
            "suggests": dict.fromkeys(["kotlinmcui", "modmenu", "kotlinmcuibackend"], "*"),
        }
        if with_ui is None:
            with_ui = spec["uiAdapter"] is not None
        if not with_ui:
            meta.update(entrypoints={}, suggests={}, breaks={})
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("fabric.mod.json", json.dumps(meta))
            zf.writestr("META-INF/MANIFEST.MF", f"Manifest-Version: 1.0\r\nFabric-Minecraft-Version: {mc}\r\n"
                        f"Fabric-Mapping-Namespace: {namespace}\r\n\r\n")
            zf.writestr("bahalo.accesswidener", self.official if aw is None else aw)
            zf.writestr("blue-archive-halo-client.mixin.json", '{"package":"mix","client":["M"]}')
            if with_ui:
                zf.writestr(halo.UI_MARKERS[spec["uiAdapter"] or "alpha32"], "io.github.u2894638479.bahalo.GuiEntry\n")
                for entry in ("GuiEntry", "ModMenuEntry"):
                    zf.writestr(f"{halo.PACKAGE}/{entry}.class", b"test")
            for entry in ["assets/blue-archive-halo/lang/zh_cn.json",
                          "mix/M.class", f"{halo.PACKAGE}/Entry.class", f"{halo.PACKAGE}/config/RingShare.class"]:
                zf.writestr(entry, b"test")

    def legacy(self):
        key = "fabric-1.20.1"
        spec = self.targets[key] = {
            "minecraft": "1.20.1", "loader": "fabric", "adapter": "1.20.1", "uiAdapter": "alpha32",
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

    def test_render_only_alpha_bundle_and_mixed_targets(self):
        key, spec, named, mapped, _ = self.legacy()
        spec["uiAdapter"] = None
        spec["widenerSha256"] = widener.fingerprint(spec, widener.rows(named, "named"), widener.rows(mapped, "intermediary"))
        (self.root / "gradle/targets.json").write_text(json.dumps(self.targets), encoding="utf-8")
        version, sha = self.manifest["version"], "f" * 40
        manifest = self.root / "releases" / f"{version}.yml"
        source = self.root / "input"
        jar = source / key / "libs" / release.artifact_name(version, spec)
        self.jar(jar, target=key, aw=mapped)
        self.jar(source / "fabric-26.2/libs" / release.artifact_name(version, self.targets["fabric-26.2"]))
        for keys in [[key], list(self.targets)]:
            data = {**self.manifest, "targets": keys, "renderOnly": [key]}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            out = self.root / f"bundle-{len(keys)}"
            release.bundle(version, sha, source, out)
            release.verify(version, sha, out)
            self.assertIn(f"{key}：仅支持 JSON", (out / "changelog.md").read_text(encoding="utf-8"))
            receipt = out / "release.json"
            payload = json.loads(receipt.read_bytes())
            self.assertEqual(payload.pop("renderOnly"), [key])
            receipt.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "metadata"):
                release.verify(version, sha, out)
        self.jar(jar, target=key, aw=mapped, with_ui=True)
        with self.assertRaisesRegex(ValueError, "GUI adapter"):
            release.inspect_jar(jar, version, spec)

    def test_render_only_must_be_explicit_pinned_and_alpha(self):
        key, spec, named, mapped, _ = self.legacy()
        spec["uiAdapter"] = None
        spec["widenerSha256"] = widener.fingerprint(spec, widener.rows(named, "named"), widener.rows(mapped, "intermediary"))
        registry = self.root / "gradle/targets.json"
        registry.write_text(json.dumps(self.targets), encoding="utf-8")
        version = self.manifest["version"]
        manifest = self.root / "releases" / f"{version}.yml"
        base = {**self.manifest, "targets": [key]}
        for override in [{}, {"renderOnly": []}, {"renderOnly": key}, {"renderOnly": None},
                         {"renderOnly": [key, key]}, {"renderOnly": ["fabric-26.2"]},
                         {"renderOnly": [key], "type": "beta"}, {"renderOnly": [key], "type": "release"},
                         {"targets": ["fabric-26.2"], "renderOnly": ["fabric-26.2"]}]:
            manifest.write_text(json.dumps({**base, **override}), encoding="utf-8")
            with self.subTest(override=override), self.assertRaises(ValueError):
                release.manifest(version)
        self.assertFalse(halo.release_enabled(spec))
        self.assertTrue(halo.release_enabled(spec, render_only=True))
        self.assertFalse(halo.release_enabled({**self.targets["fabric-26.2"], "uiAdapter": None}, render_only=True))
        for change in [{"releaseReady": False}, {"yarn": None}, {"backend": "stale"}, {"widenerSha256": None}]:
            with self.subTest(change=change):
                self.assertFalse(halo.release_enabled({**spec, **change}, render_only=True))
        (self.root / "gradle.properties").write_text("mod_version=1.2.3\n", encoding="utf-8")
        (self.root / "releases/1.2.3.yml").write_text(
            json.dumps({**base, "version": "1.2.3", "renderOnly": [key]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "alpha"):
            release.manifest("1.2.3")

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

    def test_reject_required_optional_dependency(self):
        path = self.root / "test.jar"
        self.jar(path, kotlinmcui="*")
        with self.assertRaisesRegex(ValueError, "required dependencies"):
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
