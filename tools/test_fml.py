import io
import json
import shutil
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from string import Template
from unittest.mock import patch

import halo
import halo_status
import fml
import fml_smoke
import forge_client
import fml_modern
import halo_isolated
import halo_report


class FmlTests(unittest.TestCase):
    def setUp(self):
        self.targets = json.loads((halo.ROOT / "gradle/targets.json").read_bytes())
        self.props = halo.properties(halo.ROOT / "gradle.properties")
        self.native = {n: t for n, t in self.targets.items() if t["family"] in halo.FML}

    def test_loader_metadata_and_gate(self):
        for name, t in self.native.items():
            neo = t["loader"] == "neoforge"
            path = halo.ROOT / "src/loaders" / t["loader"] / "resources" / (
                fml.NEO_TOML if neo else fml.FORGE_TOML)
            text = Template(path.read_text(encoding="utf8")).substitute(
                t, version=self.props["mod_version"], core=self.props["kotlinmcui_version"])
            data = tomllib.loads(text)
            with self.subTest(target=name):
                fml.descriptor(data, t, self.props)
                # The same render adapter can span multiple FML generations.
                majors = {"forge-1.20.1": "47", "forge-1.20.4": "49", "forge-1.20.6": "50",
                          "forge-1.21.1": "52", "forge-1.21.3": "53", "forge-1.21.4": "54",
                          "forge-1.21.5": "55", "forge-1.21.6": "56", "forge-1.21.7": "57", "forge-1.21.8": "58",
                          "forge-1.21.9": "59", "forge-1.21.10": "60", "forge-1.21.11": "61",
                          "forge-26.1": "62", "forge-26.1.1": "63", "forge-26.1.2": "64", "forge-26.2": "65",
                          "neoforge-1.20.4": "2", "neoforge-1.20.6": "3", "neoforge-1.21.1": "4",
                          "neoforge-1.21.2": "4", "neoforge-1.21.3": "5", "neoforge-1.21.4": "6",
                          "neoforge-1.21.5": "7"}
                by_hook = {"pipeline-fog": "9", "queued": "10", "queued-setup": "10", "modern": "11"}
                expected = majors[name] if name in majors else by_hook[t.get("renderHook", "modern")]
                self.assertEqual(expected, t["fmlMajor"])
                for value in ("kotlinforforge", "klf"):
                    with patch.dict(data, modLoader=value), self.assertRaisesRegex(ValueError, "JavaFML"):
                        fml.descriptor(data, t, self.props)
                self.assertEqual(t["releaseReady"], halo.release_enabled(t, self.props))
                self.assertFalse(halo.release_enabled({**t, "releaseReady": True, "modMenu": "x"}, self.props))
                dep = next(d for d in data["dependencies"][fml.MOD_ID] if d["modId"] == "kotlinmcui")
                for field, value in [("type" if neo else "mandatory", "optional" if neo else False),
                                     ("versionRange", "*"), ("modId", "kotlinmcuibackend")]:
                    with patch.dict(dep, {field: value}), self.assertRaisesRegex(ValueError, "dependency"):
                        fml.descriptor(data, t, self.props)

    def test_neo_fml2_has_its_own_filename_client_guard_and_hooks(self):
        old = self.targets["neoforge-1.20.4"]
        new = self.targets["neoforge-1.20.6"]
        self.assertEqual(fml.FORGE_TOML, fml.descriptor_path(old))
        self.assertEqual(fml.NEO_TOML, fml.descriptor_path(new))
        self.assertEqual(fml.FORGE_TOML, fml.descriptor_path(self.targets["forge-1.20.4"]))
        entry = bytes(6) + (61).to_bytes(2, "big") + b"FMLEnvironment CLIENT"
        client = b"onNeoClientTick registerNeoConfigScreen"
        classic = client + b" TickEvent$ClientTickEvent TickEvent$Phase ConfigScreenHandler$ConfigScreenFactory"
        current = client + b" ClientTickEvent$Post client/gui/IConfigScreenFactory"
        fml.check_neo_host(old, entry, client, classic)
        fml.check_neo_host(new, b"", client, current)
        for bad in (entry.replace(b"CLIENT", b"SERVER"), entry[8:], entry.replace(b"FMLEnvironment", b"")):
            with self.assertRaisesRegex(ValueError, "client guard"):
                fml.check_neo_host(old, bad, client, classic)
        for target, host in [(old, current), (new, classic), (old, current + classic),
                             (new, current + classic), (old, classic.replace(b"TickEvent$Phase", b""))]:
            with self.assertRaisesRegex(ValueError, "hook"):
                fml.check_neo_host(target, entry, client, host)
        with self.assertRaisesRegex(ValueError, "hook"):
            fml.check_neo_host(old, entry, b"onNeoClientTick", classic)
        approved = self.targets["neoforge-1.21.1"]["nativeReview"]
        borrowed = dict(approved, target="neoforge-1.20.4@" + old["loaderVersion"])
        self.assertFalse(fml.release_enabled(dict(old, releaseReady=True, nativeReview=borrowed), self.props))

    def test_26x_patched_minecraft_must_match_both_adapter_and_fog_call(self):
        adapter = "26.2"
        forge_map = False
        textures = True

        def javap(cmd, **kwargs):
            from types import SimpleNamespace
            world, setup = fml_modern.signatures(adapter, forge=forge_map)
            method, descriptor = {
                "LevelRenderer": ("submitBlockEntities", world),
                "RenderSetup": ("net.minecraft.client.renderer.rendertype.RenderSetup", setup),
                "LivingEntityRenderer": ("submit", fml_modern.PLAYER),
                "BeaconRenderer": ("submitBeaconBeam", f"({fml_modern.POSE}{fml_modern.COLLECTOR}FFIII)V"),
                "GameRenderer": ("extractCamera", "(Lnet/minecraft/client/DeltaTracker;FF)V"),
            }[cmd[-1].split(".")[-1]]
            text = f"  public void {method}();\n    descriptor: {descriptor}\n"
            if method.endswith(".RenderSetup") and textures:
                text += "  final java.util.Map textures;\n    descriptor: Ljava/util/Map;\n"
            if method == "extractCamera":
                text += "    Code:\n       // Method " + fog + "\n"
            return SimpleNamespace(stdout=text.encode())

        fog = "net/minecraft/client/renderer/fog/FogRenderer.setupFog:(Lnet/minecraft/client/Camera;" \
              "ILnet/minecraft/client/DeltaTracker;FLnet/minecraft/client/multiplayer/ClientLevel;)" \
              "Lnet/minecraft/client/renderer/fog/FogData;"
        with patch("fml_modern.subprocess.run", side_effect=javap):
            def check(mc, loader="neoforge"):
                key = loader + "-" + mc
                fml_modern.check_game(halo.ROOT, key, self.native[key])
            check("26.2")
            check("26.2", "forge")
            with self.assertRaisesRegex(ValueError, "submitBlockEntities"):
                check("26.1.2")
            adapter = "26.1"
            check("26.1.2")
            with self.assertRaisesRegex(ValueError, "RenderSetup"):
                check("26.1.2", "forge")
            forge_map = True
            check("26.1.2", "forge")
            textures = False
            with self.assertRaisesRegex(ValueError, "textures"):
                check("26.1.2", "forge")
            adapter = "26.2"
            textures = True
            fog = "missing"
            with self.assertRaisesRegex(ValueError, "fog setup"):
                check("26.2")

    def test_forge_pack_tracks_the_verified_client_not_the_adapter(self):
        for mc, version in {
            "1.20.1": dict(resource=15, data=15),
            "1.20.6": dict(resource=32, data=41),
            "1.21.8": dict(resource=64, data=81),
            "1.21.9": dict(resource_major=69, resource_minor=0, data_major=88, data_minor=0),
            "1.21.11": dict(resource_major=75, resource_minor=0, data_major=94, data_minor=1),
            "26.1": dict(resource_major=84, resource_minor=0, data_major=101, data_minor=1),
            "26.2": dict(resource_major=88, resource_minor=0, data_major=107, data_minor=1),
        }.items():
            with self.subTest(mc=mc):
                self.assertEqual(fml_smoke.pack_formats(version), self.targets["forge-" + mc]["forgePack"])

    def test_forgebootstrap_waits_for_title_before_opening_world(self):
        deferred = {key for key, t in self.native.items() if fml_smoke.defer_world(t)}
        self.assertEqual(deferred, {name for name in self.native
                                    if name.startswith("forge-") and name != "forge-1.20.1"})

    def test_forgebootstrap_checks_version_and_both_installed_jars(self):
        for t in self.native.values():
            if not t.get("forgeBootstrap"):
                continue
            mc = t["minecraft"]
            major = 25 if mc.startswith("26.") else (17 if mc == "1.20.4" else 21)
            v = t["loaderVersion"]
            self.assertFalse(t["releaseReady"])
            self.assertEqual(t["forgeBootstrap"], "srg" if major == 17 else "official")
            self.assertEqual(halo_isolated.game_java(mc), major)
            jars = [dict(name=f"net.minecraftforge:forge:{mc}-{v}:{kind}") for kind in ("universal", "client")]
            if int(t["fmlMajor"]) >= 60:
                jars.append(dict(name="io.github.llamalad7:mixinextras-forge:0.5.3"))
            self.assertEqual(fml.bundles_extras(t), major != 25)
            game = ["--launchTarget", "forge_client"]
            jvm = ["-Djava.net.preferIPv6Addresses=system"]
            if major == 25:
                jvm.append("-XX:+UseCompactObjectHeaders")
            info = dict(id=f"{mc}-forge-{v}", mainClass=fml_smoke.FORGE_MAIN, inheritsFrom=mc,
                        arguments=dict(jvm=jvm, game=game), libraries=jars)
            self.assertEqual((jvm, game), fml_smoke.forge_args(info, t))
            if len(jars) == 3:
                with self.assertRaisesRegex(ValueError, "MixinExtras"):
                    fml_smoke.forge_args({**info, "libraries": jars[:2]}, t)
            for change in [dict(libraries=jars[:1]), dict(id="other"), dict(libraries=jars * 2),
                           dict(mainClass=fml_smoke.MAIN), dict(arguments=dict(game=game, jvm=["-p"]))]:
                with self.subTest(mc=mc, change=change), self.assertRaisesRegex(ValueError, "ForgeBootstrap"):
                    fml_smoke.forge_args({**info, **change}, t)

    def test_forge_49_and_50_have_different_names_and_matrix_inputs(self):
        pose, matrix = forge_client.POSE.encode(), forge_client.MATRIX.encode()
        srg = (b"m_109599_ Lnet/minecraft/client/renderer/chunk/"
               b"SectionRenderDispatcher$CompiledSection;m_293674_()Ljava/util/List;")
        player = (b"Lnet/minecraft/client/renderer/entity/player/PlayerRenderer; "
                  b"m_7392_(Lnet/minecraft/client/player/AbstractClientPlayer;FF" + pose
                  + forge_client.BUFFER.encode() + b"I)V")
        fml.check_render_hooks("entity-120", srg, player, forge="srg")
        for naming in [None, "official"]:
            with self.assertRaisesRegex(ValueError, "world"):
                fml.check_render_hooks("entity-120", srg, player, forge=naming)
        for naming, arg, other in [("official", matrix, "srg"), ("srg", pose, "official")]:
            client = b"AFTER_ENTITIES renderCachedBeacons ()" + arg + b" (" + arg + b")" + pose
            fml.check_forge_stage(naming, client)
            with self.assertRaisesRegex(ValueError, "stack"):
                fml.check_forge_stage(other, client)

    def test_forge_game_fails_on_changed_dispatch_or_color_descriptor(self):
        from forge_client import STAGE, POSE, MATRIX, BUFFER
        def method(name, signature):
            return f"  public void {name}();\n    descriptor: {signature}\n"
        text = (method("renderLevel", "()V") + "    Code:\n"
                + STAGE + ".AFTER_ENTITIES:\n  12: aload_0\n  13: aload   6\n  15: aload   6\n"
                + STAGE + ".dispatch:(Lnet/minecraft/client/renderer/LevelRenderer;" + MATRIX * 2
                + "net/minecraft/client/renderer/chunk/SectionRenderDispatcher$CompiledSection."
                  "getRenderableBlockEntities:()Ljava/util/List;\n\n"
                + method("render", "(Lnet/minecraft/client/player/AbstractClientPlayer;FF" + POSE + BUFFER + "I)V")
                + method("renderBeaconBeam", "(" + POSE + BUFFER + "FJIII)V")
                + method("setupFog", "(Lnet/minecraft/client/Camera;"
                         "Lnet/minecraft/client/renderer/FogRenderer$FogMode;FZF)V"))
        t = self.native["forge-1.21.1"]
        forge_client.validate(text, t)
        for token in ["15: aload   6", "AFTER_ENTITIES", "FJIII", "FZF", "getRenderableBlockEntities"]:
            with self.subTest(token=token), self.assertRaises(ValueError):
                forge_client.validate(text.replace(token, "changed"), t)
        with self.assertRaisesRegex(ValueError, "renderBeaconBeam"):
            forge_client.validate(text, self.native["forge-1.20.6"])

    def test_forge_block_entity_pass_checks_production_overloads_and_order(self):
        from forge_client import PASS_ARGS, STATE, STATE_FOG, POSE, BUFFER

        def method(name, signature):
            return f"  public void {name}();\n    descriptor: {signature}\n"

        call = "// Method renderBlockEntities:(" + PASS_ARGS + ")Z"
        text = ("// Method renderEntities:()V\n" + call + "\n\n"
                + method("renderBlockEntities", "(" + PASS_ARGS + ")Z")
                + "net/minecraft/client/renderer/chunk/SectionRenderDispatcher$CompiledSection."
                  "getRenderableBlockEntities:()Ljava/util/List;\n\n"
                + method("render", "(" + STATE + POSE + BUFFER + "I)V")
                + method("renderBeaconBeam", "(" + POSE + BUFFER + "FJIII)V")
                + method("setupFog", STATE_FOG))
        for mc in ("1.21.3", "1.21.4"):
            t = self.native["forge-" + mc]
            self.assertEqual(t["levelStage"], "pass")
            forge_client.validate(text, t)
            for token in ["LivingEntityRenderState", "Frustum", "getRenderableBlockEntities",
                          "renderEntities:", "FJIII", "FogParameters"]:
                with self.subTest(mc=mc, token=token), self.assertRaises(ValueError):
                    forge_client.validate(text.replace(token, "changed"), t)
            with self.assertRaises(ValueError):
                forge_client.validate(text + call, t)
            with self.assertRaisesRegex(ValueError, "levelStage"):
                halo.check_sources(halo.ROOT / "src", dict(t, levelStage="event"))
        with self.assertRaises(ValueError):
            fml_smoke.pass_payload(dict(self.native["forge-1.21.1"], levelStage="unknown"))

    def test_forge_bus_generation_and_non_cancelling_join(self):
        common = (b"EntityRenderersEvent$RegisterRenderers registerBlockEntityRenderer "
                  b"EntityJoinLevelEvent ClientPlayerNetworkEvent$LoggingOut")
        legacy = b"getModEventBus IEventBus TickEvent$Phase"
        new = b"getModBusGroup ClientTickEvent$Post bus/CancellableEventBus"
        for bus, yes, no in [("classic", legacy, new), ("typed", new, legacy)]:
            fml.check_forge_events(bus, common + yes)
            for bad in (common + no, common + yes + no, common + yes + b"java/util/function/Predicate", yes):
                with self.assertRaisesRegex(ValueError, "event bus"):
                    fml.check_forge_events(bus, bad)

    def test_forge_pipeline_checks_the_mesh_beam_and_fog_abis(self):
        from forge_client import PASS_ARGS, STATE, STATE_FOG, POSE, BUFFER, FOG, CAMERA, PIPELINE

        def method(name, signature):
            return f"  public void {name}();\n    descriptor: {signature}\n"

        for mc in ("1.21.5", "1.21.6", "1.21.7", "1.21.8"):
            t = self.native["forge-" + mc]
            old = mc == "1.21.5"
            mesh = "SectionRenderDispatcher$CompiledSection" if old else "SectionMesh"
            fog = STATE_FOG if old else "(" + CAMERA + "IZ" + FOG
            self.assertEqual(halo.forge_bus(t), "classic" if old else "typed")
            self.assertEqual(fml_smoke.official_view(t), "legacy" if old else "scaled")
            text = ("// Method renderEntities:()V\n// Method renderBlockEntities:(" + PASS_ARGS + ")Z\n\n"
                    + method("renderBlockEntities", "(" + PASS_ARGS + ")Z")
                    + "net/minecraft/client/renderer/chunk/" + mesh + ".getRenderableBlockEntities:()Ljava/util/List;\n\n"
                    + method("render", "(" + STATE + POSE + BUFFER + "I)V")
                    + method("renderBeaconBeam", "(" + POSE + BUFFER + "FFJIII)V")
                    + method("setupFog", fog)
                    + method("register", "(" + PIPELINE + ")" + PIPELINE)
                    + "RenderPipeline$Snippet DEBUG_FILLED_SNIPPET;")
            forge_client.validate(text, t)
            for token in (mesh, "FFJIII", "DEBUG_FILLED_SNIPPET", "register", fog):
                with self.subTest(mc=mc, token=token), self.assertRaises(ValueError):
                    forge_client.validate(text.replace(token, "changed"), t)

    def test_queued_forge_client_needs_distinct_extraction_and_submission(self):
        from forge_client import CAMERA, FRUSTUM, LEVEL, POSE, STORAGE, STATE, COLLECTOR, CAMERA_STATE, PIPELINE, FOG

        def method(name, signature):
            return f"  public void {name}();\n    descriptor: {signature}\n"

        extract = "(" + CAMERA + "F" + LEVEL + FRUSTUM + ")V"
        submit = "(" + POSE + LEVEL + STORAGE + ")V"
        call = "// Method submitBlockEntities:" + submit
        text = (method("renderLevel", "()V") + "// Method extractVisibleBlockEntities:" + extract + "\n\n"
                + method("extractVisibleBlockEntities", extract)
                + "net/minecraft/client/renderer/chunk/SectionMesh.getRenderableBlockEntities:()Ljava/util/List;\n\n"
                + "// Method submitEntities:()V\n" + call + "\n\n" + method("submitBlockEntities", submit)
                + method("submit", "(" + STATE + POSE + COLLECTOR + CAMERA_STATE + ")V")
                + method("submitBeaconBeam", "(" + POSE + COLLECTOR + "FFIII)V")
                + method("register", "(" + PIPELINE + ")" + PIPELINE) + "RenderPipeline$Snippet DEBUG_FILLED_SNIPPET;\n")
        for n in (9, 10, 11):
            t = self.native[f"forge-1.21.{n}"]
            fog = "(" + CAMERA + ("I" if n == 11 else "IZ") + FOG
            valid = text + method("setupFog", fog)
            forge_client.validate(valid, t)
            for token in (FRUSTUM, "getRenderableBlockEntities", call, CAMERA_STATE, "FFIII", fog):
                with self.subTest(n=n, token=token), self.assertRaises(ValueError):
                    forge_client.validate(valid.replace(token, "changed"), t)
            with self.assertRaisesRegex(ValueError, "submission"):
                forge_client.validate(valid + call, t)
            with self.assertRaisesRegex(ValueError, "levelStage"):
                halo.check_sources(halo.ROOT / "src", dict(t, levelStage="pass"))

    def test_forge_pass_requires_a_boolean_return_callback(self):
        body = ("Lnet/minecraft/client/renderer/LevelRenderer; renderBlockEntities HEAD ("
                + forge_client.PASS_ARGS + "Lorg/spongepowered/asm/mixin/injection/callback/CallbackInfoReturnable;)V"
                + " renderCachedBeacons BufferedBeaconsKt").encode()
        fml.check_forge_pass(body)
        for token in [b"Returnable", b"renderBlockEntities", b"HEAD", b"Frustum", b"BufferedBeaconsKt"]:
            with self.assertRaises(ValueError):
                fml.check_forge_pass(body.replace(token, b""))

    def test_split_neo_clients_keep_their_own_fml_version_and_launch_target(self):
        for mc, launch in [("1.20.6", "forgeclient"), ("1.21.3", "forgeclient"),
                           ("1.21.4", "neoforgeclient"), ("1.21.8", "neoforgeclient")]:
            target = self.native["neoforge-" + mc]
            game = ["--fml.neoForgeVersion", target["loaderVersion"], "--fml.fmlVersion", target["fmlMajor"] + ".0.3",
                    "--fml.mcVersion", mc, "--fml.neoFormVersion", "20250717.133445", "--launchTarget", launch]
            jvm = ["-DlibraryDirectory=${library_directory}", "-p",
                   "${library_directory}/a.jar${classpath_separator}${library_directory}/b.jar"]
            profile = dict(id=fml_smoke.profile_id(target), mainClass=fml_smoke.MAIN, inheritsFrom=mc,
                           arguments=dict(game=game, jvm=jvm))
            opts, actual = fml_smoke.bootstrap_args(profile, target)
            self.assertEqual(actual, game)
            self.assertIn("fml-libraries/a.jar:fml-libraries/b.jar", opts)
            other = "forgeclient" if launch == "neoforgeclient" else "neoforgeclient"
            for invalid in [dict(game=game[:-1] + [other], jvm=jvm),
                            dict(game=game[:3] + ["11.0.3"] + game[4:], jvm=jvm),
                            dict(game=game + ["--launchTarget", launch], jvm=jvm),
                            dict(game=game[:-1] + [None], jvm=jvm),
                            dict(game=game, jvm=jvm[:-1] + [jvm[-1] + ":elsewhere.jar"]),
                            dict(game=game, jvm=jvm[:-1] + [jvm[-1].replace("b.jar", "../b.jar")]),
                            dict(game=game, jvm=jvm[:-1])]:
                with self.subTest(mc=mc, invalid=invalid), self.assertRaises(ValueError):
                    fml_smoke.bootstrap_args(dict(profile, arguments=invalid), target)

    def test_startup_and_merged_client_are_independent(self):
        for mc, flags in [("1.21.8", (False, False)), ("1.21.9", (True, False)),
                          ("1.21.10", (True, True)), ("1.21.11", (True, True)), ("26.2", (True, True))]:
            t = self.native["neoforge-" + mc]
            self.assertEqual((fml_smoke.neo_startup(t), fml_smoke.merged_client(t)), flags)
        self.assertFalse(fml_smoke.neo_startup(self.native["forge-26.2"]))

    def test_startup_profiles_reject_bootstrap_and_mismatches(self):
        for name, target in self.native.items():
            if not fml_smoke.neo_startup(target):
                continue
            mc = target["minecraft"]
            mapping = "2" if mc.startswith("26.") else "20251209.172050"
            game = ["--fml.neoForgeVersion", target["loaderVersion"], "--fml.mcVersion", mc,
                    "--fml.neoFormVersion", mapping]
            jvm = ["-Djava.net.preferIPv6Addresses=system", "-DlibraryDirectory=${library_directory}",
                   "--add-opens", "java.base/java.lang.invoke=ALL-UNNAMED",
                   "--add-exports", "jdk.naming.dns/com.sun.jndi.dns=java.naming"]
            profile = dict(id=fml_smoke.profile_id(target), inheritsFrom=mc,
                           mainClass=fml_smoke.MODERN_MAIN, arguments=dict(game=game, jvm=jvm))
            opts, actual = fml_smoke.modern_args(profile, target)
            self.assertEqual(actual, game)
            self.assertIn("-DlibraryDirectory=fml-libraries", opts)
            other = "2" if not mc.startswith("26.") else "20251209.172050"
            for change in (dict(mainClass=fml_smoke.MAIN), dict(inheritsFrom="1.21.1"),
                           dict(arguments=dict(game=game[:-1] + [other], jvm=jvm)),
                           dict(arguments=dict(game=game + ["--launchTarget", "forgeclient"], jvm=jvm)),
                           dict(arguments=dict(game=game, jvm=jvm + ["-p", "other"]))):
                with self.subTest(name=name, change=change), self.assertRaises(ValueError):
                    fml_smoke.modern_args({**profile, **change}, target)

    def test_dispatch_supported_only_for_recognized_native_stages(self):
        for target in self.targets.values():
            self.assertEqual(fml_smoke.supports_pass_check(target), target["loader"] != "fabric")
        for name in ("forge-1.20.1", "neoforge-1.21.6"):
            self.assertFalse(fml_smoke.supports_pass_check(dict(self.targets[name], levelStage="unknown")))

    def test_event_probe_only_extracts_verified_subscription_and_referenced_helpers(self):
        stage = fml_smoke.STAGE_CLASS
        forge = f"{halo.PACKAGE}/ForgeEventsKt"
        tick = f"{halo.PACKAGE}/TickProgressKt"
        for key, helper in (("forge-1.20.1", forge), ("neoforge-1.20.6", None),
                            ("neoforge-1.21.2", tick), ("neoforge-1.21.8", tick)):
            target = self.native[key]
            with self.subTest(name=key), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "dev.jar"
                body = (helper or "no helper").encode()
                with zipfile.ZipFile(path, "w") as jar:
                    jar.writestr(stage, body)
                    for extra in (forge, tick, f"{halo.PACKAGE}/HaloMod", f"{halo.PACKAGE}/GuiEntry"):
                        jar.writestr(extra + ".class", extra.encode())
                with patch("halo.binary_path", return_value=(path, "test")), patch("halo.inspect_binary") as inspect:
                    expected = {stage: body}
                    if helper:
                        expected[helper + ".class"] = helper.encode()
                    self.assertEqual(expected, fml_smoke.pass_payload(target))
                    inspect.assert_called_once_with(halo.ROOT, path, "test", target)
                    inspect.side_effect = ValueError("invalid jar")
                    with self.assertRaisesRegex(ValueError, "invalid jar"):
                        fml_smoke.pass_payload(target)

    def test_event_probe_uses_only_the_compiler_stdlib_from_the_trusted_cache(self):
        with patch("fml_smoke.cached_mod") as cached:
            fml_smoke.event_runtime(Path("cache"))
            cache, group, artifact, version = cached.call_args.args
            self.assertEqual((cache, group, artifact), (Path("cache"), "org.jetbrains.kotlin", "kotlin-stdlib"))
            self.assertRegex(version, r"^[0-9]+[.][0-9]+[.][0-9]+$")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(FileNotFoundError, "kotlin-stdlib"):
                fml_smoke.event_runtime(Path(tmp))

    def test_event_probe_requires_both_renderer_registration_and_frame_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "mods").mkdir()
            (folder / "screenshots").mkdir()
            for shot in ("beacon.png", "player.png"):
                (folder / "screenshots" / shot).touch()
            payload = {fml_smoke.STAGE_CLASS: b"actual listener"}
            with zipfile.ZipFile(folder / "mods/halo-probe.jar", "w") as jar:
                jar.writestr(fml_smoke.STAGE_CLASS, payload[fml_smoke.STAGE_CLASS])
            log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
                   "FMLPROBE Java 21 world\nFMLPROBE fixture sections refreshed\n"
                   "FMLPROBE fixture ready\nFMLPROBE PREFLIGHT world and cameras ready\n")
            renderer = "FMLPROBE event beacon renderer constructed\n"
            frames = "FMLPROBE one beacon callback per frame\n"
            for missing in (renderer, frames):
                (folder / "run.log").write_text(log + missing)
                with self.assertRaises(ValueError):
                    fml_smoke.verify_preflight(folder, 0, 21, payload)
            (folder / "run.log").write_text(log + renderer + frames)
            fml_smoke.verify_preflight(folder, 0, 21, payload)

    def test_preflight_is_not_halo_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
                   "FMLPROBE Java 25 world\nFMLPROBE fixture sections refreshed\n"
                   "FMLPROBE fixture ready\nFMLPROBE PREFLIGHT world and cameras ready")
            (folder / "run.log").write_text(log)
            for rel in ["mods/halo-probe.jar", "screenshots/beacon.png", "screenshots/player.png"]:
                p = folder / rel
                p.parent.mkdir(exist_ok=True)
                p.touch()
            fml_smoke.verify_preflight(folder, 0, 25)
            first, second = "FMLPROBE fixture sections refreshed", "FMLPROBE fixture ready"
            for changed in [log + "\n" + second, log.replace(first + "\n" + second, second + "\n" + first)]:
                (folder / "run.log").write_text(changed)
                with self.assertRaisesRegex(ValueError, "settled fixture"):
                    fml_smoke.verify_preflight(folder, 0, 25)
            marker = "FMLPROBE loading fixture after title\n"
            for times in (0, 2):
                (folder / "run.log").write_text(marker * times + log)
                with self.assertRaisesRegex(ValueError, "after title"):
                    fml_smoke.verify_preflight(folder, 0, 25, after_title=True)
            (folder / "run.log").write_text(marker + log)
            fml_smoke.verify_preflight(folder, 0, 25, after_title=True)
            payload = {fml.FORGE_PASS: b"original"}
            with zipfile.ZipFile(folder / "mods/halo-probe.jar", "w") as jar:
                jar.writestr(fml.FORGE_PASS, b"original")
            with self.assertRaises(ValueError):
                fml_smoke.verify_preflight(folder, 0, 25, payload)
            (folder / "run.log").write_text(log + "\nFMLPROBE one beacon callback per frame")
            fml_smoke.verify_preflight(folder, 0, 25, payload)
            with self.assertRaisesRegex(ValueError, "verified beacon dispatch"):
                fml_smoke.verify_preflight(folder, 0, 25, {fml.FORGE_PASS: b"other"})
            setup = f"{halo.PACKAGE}/mixin/RenderSetupMixin.class"
            with zipfile.ZipFile(folder / "mods/halo-probe.jar", "a") as jar:
                jar.writestr(setup, b"original")
            with self.assertRaises(ValueError):
                fml_smoke.verify_preflight(folder, 0, 25, {**payload, setup: b"original"})
            with (folder / "run.log").open("a") as out:
                out.write("\nFMLPROBE render setup textures available")
            fml_smoke.verify_preflight(folder, 0, 25, {**payload, setup: b"original"})
            section = f"{halo.PACKAGE}/mixin/WorldRendererMixin.class"
            payload[section] = b"original"
            with zipfile.ZipFile(folder / "mods/halo-probe.jar", "a") as jar:
                jar.writestr(section, b"original")
            with self.assertRaises(ValueError):
                fml_smoke.verify_preflight(folder, 0, 25, payload)
            with (folder / "run.log").open("a") as out:
                out.write("\nFMLPROBE section filter installed once")
            fml_smoke.verify_preflight(folder, 0, 25, payload)
            (folder / "run.log").write_text(log)
            with self.assertRaises(ValueError):
                fml_smoke.verify_result(folder, "headless", 0)
            for line in log.splitlines():
                (folder / "run.log").write_text(log.replace(line, ""))
                with self.assertRaises(ValueError):
                    fml_smoke.verify_preflight(folder, 0, 25)
            (folder / "run.log").write_text(log)
            (folder / "mods/extra.jar").touch()
            with self.assertRaises(ValueError):
                fml_smoke.verify_preflight(folder, 0, 25)

    def test_neo_render_state_uses_the_typed_overload_and_its_own_pass(self):
        t = self.targets["neoforge-1.21.4"]
        self.assertFalse(t["releaseReady"])
        self.assertFalse(halo.release_enabled(dict(t, releaseReady=True), self.props))
        world = (b"renderBlockEntities Lnet/minecraft/client/renderer/chunk/"
                 b"SectionRenderDispatcher$CompiledSection;getRenderableBlockEntities()Ljava/util/List;")
        player = (b"Lnet/minecraft/client/renderer/entity/LivingEntityRenderer; "
                  b"render(Lnet/minecraft/client/renderer/entity/state/LivingEntityRenderState;"
                  b"Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V")
        fml.check_render_hooks(t["renderHook"], world, player)
        mesh = world.replace(b"SectionRenderDispatcher$CompiledSection", b"SectionMesh")
        for profile, correct, wrong in [("pipeline", world, mesh), ("pipeline-fog", mesh, world)]:
            fml.check_render_hooks(profile, correct, player)
            with self.assertRaisesRegex(ValueError, "world"):
                fml.check_render_hooks(profile, wrong, player)
        with self.assertRaisesRegex(ValueError, "world"):
            fml.check_render_hooks("state", world.replace(b"renderBlockEntities", b"renderLevel"), player)
        with self.assertRaisesRegex(ValueError, "overload"):
            fml.check_render_hooks("state", world, player.replace(b"LivingEntityRenderState", b"EntityRenderState"))

    def test_neo_1206_has_float_array_colors_but_not_forge_srg_names(self):
        t = self.native["neoforge-1.20.6"]
        profile = t["renderHook"]
        self.assertEqual(profile, "entity-120")
        self.assertFalse(t["releaseReady"])
        world = (b"renderLevel Lnet/minecraft/client/renderer/chunk/"
                 b"SectionRenderDispatcher$CompiledSection;getRenderableBlockEntities()Ljava/util/List;")
        player = (b"Lnet/minecraft/client/renderer/entity/player/PlayerRenderer; "
                  b"render(Lnet/minecraft/client/player/AbstractClientPlayer;FF"
                  b"Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/MultiBufferSource;I)V")
        rules = ["public net.minecraft.client.renderer.blockentity.BeaconRenderer "
                 "renderBeaconBeam(Lcom/mojang/blaze3d/vertex/PoseStack;"
                 "Lnet/minecraft/client/renderer/MultiBufferSource;FJII[F)V"]
        fml.check_render_hooks(profile, world, player, neo=True)
        fml.check_beam_rule(profile, rules, official=True)
        with self.assertRaisesRegex(ValueError, "world"):
            fml.check_render_hooks(profile, world, player)
        with self.assertRaisesRegex(ValueError, "beacon"):
            fml.check_beam_rule(profile, rules)
        with self.assertRaisesRegex(ValueError, "beacon"):
            fml.check_beam_rule("entity", rules, official=True)

    def test_neo_stage_selection_and_registration(self):
        event = b"net/neoforged/neoforge/client/event/RenderLevelStageEvent"
        enum = event + b"$Stage; AFTER_ENTITIES renderCachedBeacons"
        typed = b"(L" + event + b"$AfterEntities;)V renderCachedBeacons"
        for name, t in self.native.items():
            if t["loader"] != "neoforge":
                continue
            if t["family"] == "neoforge-modern":
                self.assertEqual(t["levelStage"], "modern")
                self.assertFalse(t["releaseReady"])
                continue
            if t["renderHook"].startswith("queued"):
                self.assertEqual(t["levelStage"], "queued")
                continue
            is_typed = name in {"neoforge-1.21.6", "neoforge-1.21.7", "neoforge-1.21.8"}
            with self.subTest(name=name):
                fml.check_level_stage(t["levelStage"], typed if is_typed else enum)
                with self.assertRaisesRegex(ValueError, "beacon stage"):
                    fml.check_level_stage(t["levelStage"], enum if is_typed else typed)
        for v, stage in [("8", "other"), ("8", "queued"), ("9", "typed")]:
            with self.assertRaisesRegex(ValueError, "levelStage"):
                halo.check_sources(halo.ROOT / "src", dict(self.targets["neoforge-1.21." + v], levelStage=stage))

    def test_pipeline_requires_matching_fog_and_access_rules(self):
        owner = "public net.minecraft.client.renderer.RenderPipelines "
        pipe = "Lcom/mojang/blaze3d/pipeline/RenderPipeline;"
        rules = [owner + "DEBUG_FILLED_SNIPPET", f"{owner}register({pipe}){pipe}"]
        old = b"Lnet/minecraft/client/renderer/FogRenderer; setupFog"
        new = (b"Lnet/minecraft/client/renderer/fog/FogRenderer; "
               b"setupFog(Lnet/minecraft/client/Camera;IZLnet/minecraft/client/DeltaTracker;"
               b"FLnet/minecraft/client/multiplayer/ClientLevel;)Lorg/joml/Vector4f;")
        latest = new.replace(b"IZL", b"IL")
        for mc, fog, wrong in [("1.21.5", old, new), ("1.21.6", new, old), ("1.21.7", new, old),
                               ("1.21.8", new, old), ("1.21.9", new, latest), ("1.21.10", new, latest),
                               ("1.21.11", latest, new)]:
            t = self.native["neoforge-" + mc]
            self.assertFalse(t["releaseReady"])
            self.assertFalse(halo.release_enabled(dict(t, releaseReady=True), self.props))
            profile = t["renderHook"]
            fml.check_pipeline(profile, fog, rules)
            with self.assertRaisesRegex(ValueError, "fog mixin"):
                fml.check_pipeline(profile, wrong, rules)
            with self.assertRaisesRegex(ValueError, "access transformer"):
                fml.check_pipeline(profile, fog, rules[:1])
        with self.assertRaisesRegex(ValueError, "fog mixin"):
            fml.check_pipeline("pipeline-fog", new.replace(b"IZL", b"IL"), rules)

    def test_queued_render_hooks_reject_the_vanilla_forwarder_and_player_bridge(self):
        frustum = b"Lnet/minecraft/client/renderer/culling/Frustum;"
        world = (b"extractVisibleBlockEntities(Lnet/minecraft/client/Camera;"
                 b"FLnet/minecraft/client/renderer/state/LevelRenderState;" + frustum + b")V "
                 b"Lnet/minecraft/client/renderer/chunk/SectionMesh;getRenderableBlockEntities()Ljava/util/List;")
        player = (b"Lnet/minecraft/client/renderer/entity/LivingEntityRenderer; "
                  b"submit(Lnet/minecraft/client/renderer/entity/state/LivingEntityRenderState;"
                  b"Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/SubmitNodeCollector;"
                  b"Lnet/minecraft/client/renderer/state/CameraRenderState;)V")
        for profile in ("queued", "queued-setup"):
            fml.check_render_hooks(profile, world, player)
            with self.assertRaisesRegex(ValueError, "world"):
                fml.check_render_hooks(profile, world.replace(frustum, b""), player)
            with self.assertRaisesRegex(ValueError, "overload"):
                fml.check_render_hooks(profile, world, player.replace(b"LivingEntityRenderState", b"EntityRenderState"))

    def test_queued_cache_is_submitted_without_a_second_event_pass(self):
        listener = b"registerBlockEntityRenderer"
        mixin = (b"submitBlockEntities ClientCacheBeaconsRenderer "
                 b"(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/state/LevelRenderState;"
                 b"Lnet/minecraft/client/renderer/SubmitNodeStorage;"
                 b"Lorg/spongepowered/asm/mixin/injection/callback/CallbackInfo;)V")
        fml.check_level_stage("queued", listener, mixin)
        for broken in (None, mixin.replace(b"SubmitNodeStorage", b"SubmitNodeCollector"),
                       mixin.replace(b"submitBlockEntities", b"extractVisibleBlockEntities")):
            with self.assertRaisesRegex(ValueError, "submission"):
                fml.check_level_stage("queued", listener, broken)
        with self.assertRaisesRegex(ValueError, "registration"):
            fml.check_level_stage("queued", listener + b"renderCachedBeacons", mixin)
        with self.assertRaisesRegex(ValueError, "unexpected queued"):
            fml.check_level_stage("typed", listener, mixin)

    def test_queued_beam_uses_the_collector_and_no_world_time(self):
        rule = ("public net.minecraft.client.renderer.blockentity.BeaconRenderer "
                "submitBeaconBeam(Lcom/mojang/blaze3d/vertex/PoseStack;"
                "Lnet/minecraft/client/renderer/SubmitNodeCollector;FFIII)V")
        for profile in ("queued", "queued-setup"):
            fml.check_beam_rule(profile, [rule])
            with self.assertRaisesRegex(ValueError, "access transformer"):
                fml.check_beam_rule(profile, [rule.replace("FFIII", "FFJIII")])

    def test_no_provider_linkage_or_shaded_runtime(self):
        for neo in (True, False):
            for name, body in [(halo.PACKAGE + "/Client.class", b"thedarkcolour/kotlinforforge/forge/Example"),
                               (halo.PACKAGE + "/Client.class", b"dev/nyon/klf/Example"),
                               ("kotlin/Unit.class", b"")]:
                with self.subTest(neo=neo, name=name, body=body), zipfile.ZipFile(io.BytesIO(), "w") as jar:
                    jar.writestr(name, body)
                    with self.assertRaisesRegex(ValueError, "foreign loader|bundled class"):
                        fml.check_classes(jar, neo)

    def test_no_build_provider(self):
        build = (halo.ROOT / "gradle/halo-fml.gradle").read_text(encoding="utf8").lower()
        for provider in ("thedarkcolour", "kotlinforforge", "kotlinlangforge", "dev.nyon"):
            self.assertNotIn(provider, build)

    def test_production_profile_ids(self):
        self.assertEqual("forge-1.20.1-47.4.6", fml_smoke.profile_id(self.native["forge-1.20.1"]))
        self.assertEqual("neoforge-21.1.219", fml_smoke.profile_id(self.native["neoforge-1.21.1"]))

    def test_isolation_and_round_trip_evidence(self):
        log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
               "FMLPROBE GuiEntry count=1\nFMLPROBE nativeMenu=false\n"
               "FMLPROBE saved/reloaded HUD restored\nFMLPROBE PASS headless\n")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "screenshots").mkdir()
            for name in ("beacon.png", "player.png"):
                (folder / "screenshots" / name).touch()
            (folder / "config").mkdir()
            path = folder / "config" / fml_smoke.CONFIG
            cfg = json.loads((halo.ROOT / "src/clientTest/config" / fml_smoke.CONFIG).read_bytes())
            cfg["special"].pop("clientCache")
            path.write_text(json.dumps(cfg), encoding="utf8")
            result = folder / "run.log"
            result.write_text(log, encoding="utf8")
            fml_smoke.verify_result(folder, "headless", 0)
            for mode, code, text in [("headless", 1, log), ("full", 0, log), ("headless", 0, log + "FMLPROBE FAIL"),
                                     ("headless", 0, log.replace("No Output", "Other"))]:
                result.write_text(text, encoding="utf8")
                with self.assertRaisesRegex(ValueError, "Native client failed"):
                    fml_smoke.verify_result(folder, mode, code)
            result.write_text(log, encoding="utf8")
            cfg["levels"]["1"].pop()
            path.write_text(json.dumps(cfg), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "round trip"):
                fml_smoke.verify_result(folder, "headless", 0)

    def test_shader_checks_both_captures_and_does_not_pass_on_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "screenshots").mkdir()
            for name in ("beacon.png", "player.png"):
                (folder / "screenshots" / name).write_bytes(b"pixels")
            (folder / "config").mkdir()
            (folder / "config" / fml_smoke.CONFIG).write_bytes(
                (halo.ROOT / "src/clientTest/config" / fml_smoke.CONFIG).read_bytes())
            log = ("HALO ISOLATED Xvfb :142\nOpenAL initialized on device No Output\nHALOTEST CURSOR suppressed\n"
                   "FMLPROBE GuiEntry count=1\nFMLPROBE nativeMenu=false\n"
                   "FMLPROBE graphics=beacon.png shaders=true pack=Test.zip\n"
                   "FMLPROBE graphics=player.png shaders=true pack=Test.zip\n"
                   "FMLPROBE saved/reloaded HUD restored\nFMLPROBE PASS shader\n")
            path = folder / "run.log"
            path.write_text(log, encoding="utf8")
            self.assertEqual(fml_smoke.verify_result(folder, "shader", 0, "Test.zip"), "PASS")
            for change in [log.replace("player.png shaders=true", "player.png shaders=false"),
                           log.replace("Test.zip", "Other.zip"), log.replace("Test.zip", "Test.zip.old"),
                           log.replace("beacon.png", "player.png")]:
                path.write_text(change, encoding="utf8")
                with self.assertRaises(ValueError):
                    fml_smoke.verify_result(folder, "shader", 0, "Test.zip")
            path.write_text(log.replace("PASS shader", "REVIEW shader"), encoding="utf8")
            self.assertEqual(fml_smoke.verify_result(folder, "shader", 0, "Test.zip"), "REVIEW")

    def test_native_matrix_binds_jar_provider_profile_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            name = "forge-1.20.1"
            folder = work / "fml" / ("20261226-200000-000000-" + name + "-edit")
            for sub in ("screenshots", "mods", "config"):
                (folder / sub).mkdir(parents=True)
            for shot in ["beacon", "player", "ui", *fml.EDIT_SHOTS]:
                (folder / "screenshots" / (shot + ".png")).write_bytes(b"pixels")
            (folder / "mods/halo.jar").write_bytes(b"tested")
            (folder / "mods/host.jar").write_bytes(b"host")
            (folder / "mods/halo-probe.jar").write_bytes(b"probe")
            (folder / "run.log").write_bytes(b"test")
            (folder / "config" / fml_smoke.CONFIG).write_bytes(b"{}")
            mods = halo_isolated.hashes(folder)
            (folder / "isolated.json").write_text(json.dumps({"args": ["-Dhalo.mode=edit"], "mods": mods}))
            data = dict(result="PASS", runtime="isolated", scope="fml", target=name, mode="edit",
                        profile="full", minecraft="1.20.1", jar="halo.jar", mods=["host.jar"],
                        sha256=mods["halo.jar"], proof=fml.proof(folder, "edit", None))
            (folder / "case.json").write_text(json.dumps(data))
            jar = dict(binary="PASS", jar="halo.jar", sha256=mods["halo.jar"])
            rows = halo_status.latest(work, {name: jar, "fabric-1.20.1": jar})
            self.assertEqual(rows[name][0]["result"], "PASS")
            self.assertEqual(rows["fabric-1.20.1"], [])
            self.assertEqual(halo_status.latest(work, {name: dict(jar, sha256="wrong")})[name], [])
            report = halo_report.render(work / "fml", halo_report.collect(work / "fml"))
            self.assertIn("preview.png", report)
            for rel in ("screenshots/edited.png", "mods/host.jar", "run.log", "config/" + fml_smoke.CONFIG):
                path = folder / rel
                old = path.read_bytes()
                path.write_bytes(b"tampered")
                self.assertEqual(halo_status.latest(work, {name: jar})[name][0]["result"], "REVIEW")
                path.write_bytes(old)

            # The latest unified batch must supersede, not duplicate, a standalone run.
            newer = work / "matrix/20261226-210000-000000" / name / "01-edit"
            shutil.copytree(folder, newer)
            row, = halo_status.latest(work, {name: jar})[name]
            self.assertEqual("PASS", row["result"])
            self.assertTrue(row["folder"].startswith("matrix/"))
            (newer / "run.log").unlink()
            row, = halo_status.latest(work, {name: jar})[name]
            self.assertEqual("REVIEW", row["result"])

    def test_affected_includes_users_of_the_shared_yarn_family(self):
        def selected(path):
            return set(halo.affected(self.targets, [path]))
        yarn = {n for n, t in self.native.items() if t["family"] in halo.FML_YARN}
        self.assertEqual(yarn, selected("src/loaders/fml/kotlin/common.kt"))
        events = {"forge-1.20.1", "forge-1.20.4", "forge-1.20.6", "forge-1.21.1"}
        passes = {f"forge-1.21.{i}" for i in range(3, 9)}
        queued = {f"forge-1.21.{i}" for i in range(9, 12)}
        modern = {"forge-" + version for version in ("26.1", "26.1.1", "26.1.2", "26.2")}
        self.assertEqual(events | passes | queued | modern, selected("src/loaders/forge/kotlin/Entry.kt"))
        self.assertEqual(events | passes | queued, selected("src/loaders/forge/yarn/kotlin/ForgeMods.kt"))
        newer = queued | {f"forge-1.21.{i}" for i in (6, 7, 8)}
        self.assertEqual(queued, selected("src/loaders/forge/stages/queued/yarn.tiny"))
        self.assertEqual(newer | modern, selected("src/loaders/forge/bus/typed/kotlin/ForgeEvents.kt"))
        self.assertEqual(newer, selected("src/loaders/forge/bus/typed/yarn/kotlin/RenderBus.kt"))
        self.assertEqual((events | passes) - newer, selected("src/loaders/forge/bus/classic/kotlin/ForgeEvents.kt"))
        self.assertEqual(events, selected("src/loaders/forge/stages/event/kotlin/BeaconStage.kt"))
        fml2 = {"neoforge-1.20.4"}
        self.assertEqual(fml2, selected("src/loaders/neoforge/host/fml2/kotlin/NeoHost.kt"))
        self.assertEqual({k for k in self.native if k.startswith("neoforge-")} - fml2,
                         selected("src/loaders/neoforge/host/current/kotlin/NeoHost.kt"))
        self.assertEqual(passes, selected("src/loaders/forge/stages/pass/java/BeaconPassMixin.java"))
        self.assertEqual(set(self.targets) - set(self.native), selected("src/loaders/fabric/kotlin/ModMenuEntry.kt"))
        self.assertEqual(yarn, set(self.native) & selected("src/families/fabric-legacy/client/kotlin/ClientBridge.kt"))
        for hook, owners in [("entity", events | {"neoforge-1.21.1", "neoforge-1.20.6", "neoforge-1.20.4"}),
                             ("state", passes | {f"neoforge-1.21.{i}" for i in range(2, 9)}),
                             ("queued", queued | {f"neoforge-1.21.{i}" for i in range(9, 12)})]:
            affected = selected(f"src/families/fabric-legacy/hooks/{hook}/java/mixin.java")
            self.assertEqual(set(self.native) & affected, owners)

    def test_fabric_coverage_is_not_public_fml_support(self):
        public = {"core": {"minecraft": ["1.20.1", "1.21.1"]}}
        with tempfile.TemporaryDirectory() as tmp, patch("halo_coverage.coverage", return_value=public), \
                patch("halo.properties", return_value=self.props):
            data = halo_status.summary(Path(tmp), self.native, modrinth=["a", "b"])
            for row in data["targets"].values():
                self.assertNotIn("missing", row)
                self.assertEqual(row["cases"], [])
