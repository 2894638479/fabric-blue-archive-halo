import io
import tempfile
import unittest
import zipfile
from pathlib import Path

import fml
import fml_render as render
import fml_smoke as smoke
import halo


class RenderComponentTests(unittest.TestCase):
    @staticmethod
    def components(extra=b""):
        pkg = halo.PACKAGE
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as z:
            z.writestr(render.STAGE, f"(L{pkg}/render/Renderer;)V")
            z.writestr(f"{pkg}/render/Renderer.class", f"{pkg}/config/Config$$serializer")
            z.writestr(f"{pkg}/config/Config$$serializer.class", f"{pkg}/BeaconStageKt".encode() + b"\0" + extra)
            z.writestr(f"{pkg}/mixin/LevelRendererMixin.class", b"mixin")
            z.writestr(f"{pkg}/ModernClientKt.class", b"tick")
            z.writestr(f"{pkg}/ui/Page.class", b"page")
            for name in render.ENTRY_POINTS:
                z.writestr(name, b"entry")
            for name in (halo.UI_MARKER, fml.FORGE_TOML, fml.MIXINS, fml.AT, render.TEXTURE):
                z.writestr(name, name)
        with zipfile.ZipFile(raw) as jar:
            return render.components(jar, {"family": "forge-modern"})

    def test_transitive_render_code_only_including_inner_classes_and_cycles(self):
        payload = self.components()
        pkg = halo.PACKAGE
        self.assertEqual(set(payload), {
            render.STAGE, f"{pkg}/ModernClientKt.class", f"{pkg}/render/Renderer.class",
            f"{pkg}/config/Config$$serializer.class", f"{pkg}/mixin/LevelRendererMixin.class",
            fml.MIXINS, fml.AT, render.TEXTURE})
        self.assertEqual(payload[render.STAGE], f"(L{pkg}/render/Renderer;)V".encode())
        self.assertEqual(payload[fml.MIXINS], fml.MIXINS.encode())

    def test_no_ui_or_mod_entry_even_via_nested_dependency(self):
        for ref in ["HaloMod", "Client", "GuiEntry", "ui/Page", "kotlinmcui"]:
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, "UI or mod entry"):
                self.components(f"{halo.PACKAGE}/{ref}".encode())

    def test_probe_requires_matching_component_bytes_and_render_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mods").mkdir()
            (root / "screenshots").mkdir()
            for shot in ("beacon", "player"):
                (root / f"screenshots/{shot}.png").touch()
            jar = root / "mods/halo-probe.jar"
            payload = self.components()
            with zipfile.ZipFile(jar, "x") as z:
                for key, body in payload.items():
                    z.writestr(key, body)
            log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
                   "FMLPROBE Java 25 world\nFMLPROBE fixture sections refreshed\nFMLPROBE fixture ready\n"
                   "FMLPROBE component pixels direct\nFMLPROBE PREFLIGHT world and cameras ready\n")
            (root / "run.log").write_text(log)
            smoke.verify_preflight(root, 0, 25, payload, render="direct")
            for mode in (None, "cached", "bad"):
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    smoke.verify_preflight(root, 0, 25, payload, render=mode)
            with self.assertRaises(ValueError):
                smoke.verify_preflight(root, 0, 25)
            with self.assertRaisesRegex(ValueError, "verified beacon"):
                smoke.verify_preflight(root, 0, 25, {**payload, fml.AT: b"edited"}, render="direct")
            with self.assertRaises(ValueError):
                smoke.verify_result(root, "direct", 0)
            with zipfile.ZipFile(jar, "a") as z:
                z.writestr(halo.UI_MARKER, b"entry")
            with self.assertRaisesRegex(ValueError, "UI entry"):
                smoke.verify_preflight(root, 0, 25, payload, render="direct")
