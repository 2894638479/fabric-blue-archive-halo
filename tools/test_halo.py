import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
import zipfile
from unittest.mock import patch

import halo


class TargetTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        # Mutate a private source snapshot, never a working tree or a Gradle cache.
        shutil.copytree(halo.ROOT / "src", self.root / "src")
        for path in ["gradle.properties", "gradle/targets.json", "build.gradle", "builds/fabric-legacy/build.gradle",
                     "builds/forge/build.gradle", "builds/neoforge/build.gradle", "builds/neoforge-modern/build.gradle",
                     "builds/forge-modern/build.gradle"]:
            to = self.root / path
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(halo.ROOT / path, to)
        self.registry = self.root / "gradle/targets.json"
        self.targets = json.loads(self.registry.read_text(encoding="utf-8"))

    def write(self):
        self.registry.write_text(json.dumps(self.targets), encoding="utf-8")

    def test_build_routing(self):
        targets = halo.check(self.root)
        for name, where in [("fabric-26.2", "."), ("fabric-1.21.1", "builds/fabric-legacy"),
                            ("forge-1.20.1", "builds/forge"), ("neoforge-1.21.1", "builds/neoforge"),
                            ("neoforge-26.2", "builds/neoforge-modern"), ("forge-26.2", "builds/forge-modern")]:
            with patch("halo.subprocess.run") as run, patch("halo.check_jar") as verify, \
                    patch("fml_modern.check_game") as game:
                run.return_value.returncode = 0
                run.return_value.stdout = b""
                halo.build(self.root, name, targets[name])
                self.assertEqual(self.root / where, run.call_args.kwargs["cwd"])
                self.assertIn("-PhaloTarget=" + name, run.call_args.args[0])
                verify.assert_called_once_with(self.root, name, targets[name])
                self.assertEqual(game.called, name in {"neoforge-26.2", "forge-26.2"})

    def test_invalid_pack_formats_fail_before_build(self):
        for name, formats in [
                ("forge-1.20.1", {"pack_format": 22}),
                ("forge-1.21.4", {"pack_format": 15, "supported_formats": [46, 61]}),
                ("forge-1.21.8", {"pack_format": 64}),
                ("forge-1.21.9", {"pack_format": 69}),
                ("forge-26.2", {"max_format": 88, "min_format": 107}),
                ("forge-26.2", None),
                ("neoforge-26.2", {"max_format": 107, "min_format": 88})]:
            with self.subTest(name=name, formats=formats), self.assertRaisesRegex(ValueError, "Forge"):
                original = self.targets[name]
                self.targets[name] = {**original, "forgePack": formats}
                self.write()
                self.targets[name] = original
                halo.check(self.root)

    def test_official_forge_never_uses_a_yarn_mapping_or_borrowed_neo_review(self):
        name = "forge-26.1.2"
        target = self.targets[name]
        self.assertFalse(halo.release_enabled(dict(target, releaseReady=True), self.targets))
        for change in [dict(yarn="26.1.2+build.1"), dict(fmlMajor="11"), dict(loaderVersion="26.1.2.130"),
                       dict(adapter="26.2"), dict(levelStage="queued"), dict(forgeBootstrap="srg"),
                       dict(nativeReview={}), dict(releaseReady=True), dict(family="forge-yarn")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.targets[name] = {**target, **change}
                self.write()
                halo.check(self.root)

    def test_neo_modern_does_not_borrow_yarn_a_fabric_loader_or_a_release_review(self):
        name = "neoforge-26.2"
        target = self.targets[name]
        self.assertFalse(halo.release_enabled(dict(target, releaseReady=True), {}))
        for change in [dict(adapter="26.1"), dict(loaderVersion="26.1.2.130"), dict(yarn="26.2+build.1"),
                       dict(renderHook="queued"), dict(levelStage="typed"), dict(fabricApi="1"),
                       dict(fmlMajor="10"), dict(nativeReview={}), dict(releaseReady=True)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.targets[name] = {**target, **change}
                self.write()
                halo.check(self.root)

    def test_fabric_events_cannot_leak_into_modern_neo(self):
        src = self.root / "src"
        path = src / "families/fabric-modern/client/kotlin" / halo.PACKAGE / "HaloPipeline.kt"
        path.write_text("import net.fabricmc.loader.api.FabricLoader", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "foreign loader"):
            halo.check_sources(src, self.targets["neoforge-26.2"])

    def test_reject_divergent_core_copy(self):
        path = self.root / "src/adapters/1.20.1/client/kotlin" / halo.PACKAGE / "config/RingShare.kt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("// stale version", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate source.*RingShare.kt"):
            halo.check(self.root)

    def test_reject_gui_import_in_common(self):
        path = self.root / "src/common/kotlin" / halo.PACKAGE / "Leak.kt"
        path.write_text("import io.github.u2894638479.kotlinmcui.dsl.root", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "GUI dependency"):
            halo.check(self.root)

    def test_wrong_adapter_or_family(self):
        target = self.targets["fabric-1.20.1"]
        for change in [{"adapter": "1.2.3"}, {"family": "fabric-modern"}, {"widenerSha256": None},
                       {"widenerSha256": "0" * 63}, {"widenerSha256": 10 ** 63},
                       {"uiCore": "alpha99"}, {"uiAdapter": "alpha99"}, {"yarn": "1.21.1+build.3"}, {"adapter": "../26.2"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.targets["fabric-1.20.1"] = {**target, **change}
                self.write()
                halo.check(self.root)

    def test_hook_sources_are_scoped_and_checked(self):
        hooks = self.root / "src/families/fabric-legacy/hooks"
        state = hooks / "state/kotlin" / halo.PACKAGE / "RenderHooks.kt"
        state.write_text("import io.github.u2894638479.kotlinmcui.dsl.root", encoding="utf-8")
        # Only entity targets are allowed to ignore the state hook.
        halo.check_sources(self.root / "src", self.targets["fabric-1.21.1"])
        for name in ("fabric-1.21.2", "fabric-1.21.3", "fabric-1.21.4"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "GUI dependency"):
                halo.check_sources(self.root / "src", self.targets[name])
        for name in ("fabric-1.21.1", "fabric-26.2"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "renderHook"):
                halo.check_sources(self.root / "src", {**self.targets[name], "renderHook": "../state"})

    def test_legacy_profile_requires_one_complete_set_of_hooks(self):
        path = self.root / "src/families/fabric-legacy/hooks.json"
        profiles = json.loads(path.read_text(encoding="utf-8"))
        target = self.targets["fabric-1.21.5"]
        key = target["renderHook"]
        parts = profiles[key]
        for variant, reason in [
                (parts + ["../state"], "invalid renderHook"),
                (parts + ["unknown"], "missing renderHook"),
                (parts + [parts[0]], "duplicate renderHook"),
                (parts + ["world-1217"], "duplicate source"),
                (parts + ["queued"], "one render output"),
                ([p for p in parts if p != "buffered"], "one render output"),
                ([p for p in parts if p != "pipeline"], "missing.*RingLayer.kt"),
                ([p for p in parts if p != "layer-multiphase"], "missing.*LayerFactory.kt"),
                ([p for p in parts if p != "argb"], "missing.*Entry.kt")]:
            with self.subTest(parts=variant), self.assertRaisesRegex(ValueError, reason):
                path.write_text(json.dumps({**profiles, key: variant}), encoding="utf-8")
                halo.check_sources(self.root / "src", target)

    def test_queued_world_hook_is_required_only_for_queued_targets(self):
        queued = self.root / "src/families/fabric-legacy/hooks/queued"
        (queued / "java" / halo.PACKAGE / "mixin/QueuedWorldMixin.java").unlink()
        halo.check_sources(self.root / "src", self.targets["fabric-1.21.8"])
        with self.assertRaisesRegex(ValueError, "QueuedWorldMixin.java"):
            halo.check_sources(self.root / "src", self.targets["fabric-1.21.9"])

    def test_queued_targets_share_beacon_renderer_but_not_layer_or_fog(self):
        src = self.root / "src"
        old = self.targets["fabric-1.21.10"]
        new = self.targets["fabric-1.21.11"]
        for target, other in [(old, new), (new, old)]:
            with self.subTest(version=target["minecraft"]), self.assertRaisesRegex(ValueError, "duplicate source|missing"):
                halo.check_sources(src, {**target, "renderHook": other["renderHook"]})

        shared = src / "families/fabric-legacy/hooks/queued/kotlin" / halo.PACKAGE
        (shared / "render/BeaconHaloRenderer.kt").unlink()
        for target in [self.targets["fabric-1.21.9"], old, new]:
            with self.subTest(version=target["minecraft"]), self.assertRaisesRegex(ValueError, "BeaconHaloRenderer.kt"):
                halo.check_sources(src, target)
        halo.check_sources(src, self.targets["fabric-1.21.8"])

    def test_headless_release_needs_explicit_review_but_not_a_graphical_backend(self):
        target = self.targets["fabric-1.21.4"]
        self.assertFalse(target["releaseReady"])
        self.assertNotIn("backend", target)
        halo.check(self.root)
        target["releaseReady"] = True
        self.write()
        with self.assertRaisesRegex(ValueError, "release status"):
            halo.check(self.root)
        props = self.root / "gradle.properties"
        old = halo.properties(props)["kotlinmcui_headless_minecraft"]
        key = "kotlinmcui_headless_minecraft=" + old
        props.write_text(props.read_text(encoding="utf8").replace(key, key + ",1.21.4"), encoding="utf8")
        halo.check(self.root)
        target["releaseReady"] = False
        del target["modMenu"]
        self.write()
        with self.assertRaisesRegex(ValueError, "missing dependency"):
            halo.check(self.root)

    def make_jar(self, declaration=None):
        name = "fabric-26.2"
        target = self.targets[name]
        props = halo.properties(self.root / "gradle.properties")
        version = props["mod_version"] + "+26.2+fabric"
        path = self.root / "build/targets" / name / "libs" / f"{props['archives_base_name']}-{version}.jar"
        path.parent.mkdir(parents=True, exist_ok=True)
        depends = dict.fromkeys(["java", "fabricloader", "fabric-api", "fabric-language-kotlin"], "*")
        meta = {"id": "blue-archive-halo", "version": version, "depends": {**depends, "minecraft": "26.2"},
                "environment": "client", "accessWidener": "bahalo.accesswidener", "mixins": ["blue-archive-halo-client.mixin.json"],
                "entrypoints": {key: [{"value": "io.github.u2894638479.bahalo." + cls, "adapter": "kotlin"}]
                                for key, cls in [("client", "Entry"), ("modmenu", "ModMenuEntry")]},
                "suggests": {"modmenu": "*"}}
        meta["depends"]["kotlinmcui"] = props["kotlinmcui_version"]
        marker = halo.UI_MARKER
        with zipfile.ZipFile(path, "w") as jar:
            jar.writestr("fabric.mod.json", json.dumps(meta))
            jar.writestr("blue-archive-halo-client.mixin.json", '{"package":"mix","client":["Render"]}')
            for file in ["Entry", "config/RingShare", "GuiEntry", "ModMenuEntry"]:
                jar.writestr(f"{halo.PACKAGE}/{file}.class", b"")
            jar.write(self.root / "src/adapters/26.2/main/resources/bahalo.accesswidener", "bahalo.accesswidener")
            jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nFabric-Minecraft-Version: 26.2\r\n"
                         "Fabric-Mapping-Namespace: official\r\n\r\n")
            jar.writestr("assets/blue-archive-halo/lang/zh_cn.json", b"")
            if declaration is None:
                jar.write(self.root / "src/gui/resources" / marker, marker)
            else:
                jar.writestr(marker, declaration)
        return name, target, path

    def test_jar_guards(self):
        name, target, path = self.make_jar()
        with self.assertRaisesRegex(ValueError, "missing mixin"):
            halo.check_jar(self.root, name, target)
        with zipfile.ZipFile(path, "a") as jar:
            jar.writestr("mix/Render.class", b"")
        halo.check_jar(self.root, name, target)
        with zipfile.ZipFile(path, "a") as jar:
            jar.writestr(halo.LEGACY_MARKER, "obsolete")
        with self.assertRaisesRegex(ValueError, "wrong GUI entry"):
            halo.check_jar(self.root, name, target)
        with zipfile.ZipFile(path, "a") as jar:
            jar.writestr("test/HaloTest.class", b"")
        with self.assertRaisesRegex(ValueError, "contaminated"):
            halo.check_jar(self.root, name, target)

    def test_reject_stale_mixin_after_switching_sources(self):
        name, target, path = self.make_jar()
        with zipfile.ZipFile(path, "a") as jar:
            jar.writestr("mix/Render.class", b"")
            jar.writestr("mix/Render$Inner.class", b"")
        halo.check_jar(self.root, name, target)
        with zipfile.ZipFile(path, "a") as jar:
            jar.writestr("mix/OldRender.class", b"")
        with self.assertRaisesRegex(ValueError, "undeclared mixin.*OldRender"):
            halo.check_jar(self.root, name, target)

    def test_registry_rejects_missing_client_or_duplicate_entries(self):
        entry = "io.github.u2894638479.bahalo.GuiEntry"
        for bad in [entry, entry + " server", (entry + " client\n") * 2]:
            with self.subTest(bad=bad):
                name, target, path = self.make_jar(bad)
                with zipfile.ZipFile(path, "a") as jar:
                    jar.writestr("mix/Render.class", b"")
                with self.assertRaisesRegex(ValueError, "wrong GUI entry declaration"):
                    halo.check_jar(self.root, name, target)

    def test_duplicate_key(self):
        self.registry.write_text('{"fabric-26.2": {}, "fabric-26.2": {}}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            halo.check(self.root)


if __name__ == "__main__":
    unittest.main()
