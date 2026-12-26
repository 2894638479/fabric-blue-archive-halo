"""Checks shared by native Forge and NeoForge builds, test reports and releases."""
import hashlib
import io
import json
import re
import tomllib
import zipfile

import forge_client
import halo
import halo_isolated


MOD_ID = "blue_archive_halo"
MIXINS = "blue-archive-halo-client.mixin.json"
FORGE_PASS = "bahalo-pass.json"
AT = "META-INF/accesstransformer.cfg"
FORGE_TOML = "META-INF/mods.toml"
NEO_TOML = "META-INF/neoforge.mods.toml"


def descriptor_path(target):
    # NeoForge FML 2 uses the old filename but its own dependency and mixin tables.
    return NEO_TOML if target["loader"] == "neoforge" and halo.neo_host(target) == "current" else FORGE_TOML


def release_enabled(target, props):
    """Never borrow a Fabric or another loader's public dependency review."""
    review = target.get("nativeReview")
    loader = halo.FML.get(target.get("family"))
    mc = target.get("minecraft", "")
    version = target.get("loaderVersion", "")
    if (target.get("family") not in halo.FML_YARN or "forgeBootstrap" in target
            or (loader == "neoforge" and (mc == "1.20.4" or target.get("fmlMajor") == "2"))
            or target.get("releaseReady") is not True or not loader or target.get("loader") != loader
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", version)
            or not re.fullmatch(r"[1-9][0-9]*", target.get("fmlMajor", ""))
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", target.get("adapter", ""))
            or not str(target.get("yarn")).startswith(mc + "+")
            or {"modMenu", "fabricApi", "backend", "kotlinForForge", "kff", "klf"}.intersection(target)
            or not isinstance(review, dict) or review.get("target") != f"{loader}-{mc}@{version}"
            or not review.get("core") or review["core"] != props.get("kotlinmcui_version")
            or not isinstance(review.get("stores"), list)
            or not all(s in ("modrinth", "curseforge") for s in review["stores"])
            or not isinstance(review.get("graphics"), list)):
        return False
    pins = [review.get("headless"), review.get("bundle"), *review["graphics"]]
    return (all(isinstance(p, str) and re.fullmatch("[0-9a-f]{64}", p) for p in pins)
            and len(set(pins)) == len(pins))


def descriptor(data, target, props):
    loader = target["loader"]
    neo = loader == "neoforge"
    mods = data["mods"]
    if (data["modLoader"] != "javafml" or data["loaderVersion"] != f"[{target['fmlMajor']},)"
            or len(mods) != 1 or mods[0]["modId"] != MOD_ID or mods[0]["version"] != props["mod_version"]):
        raise ValueError("wrong FML mod identity or JavaFML loader")
    expected = {loader: f"[{target['loaderVersion']},)", "minecraft": f"[{target['minecraft']}]",
                "kotlinmcui": f"[{props['kotlinmcui_version']}]"}
    deps = data["dependencies"][MOD_ID]
    if (len(deps) != len(expected) or {d["modId"]: d["versionRange"] for d in deps} != expected
            or not all(d["side"] == "CLIENT" and (d.get("type") == "required" if neo
                                                   else d.get("mandatory") is True) for d in deps)):
        raise ValueError("wrong FML dependency set or version range")
    if neo and data.get("mixins") != [{"config": MIXINS}]:
        raise ValueError("missing NeoForge mixin registration")


def check_classes(jar, neo, *, official=False):
    illegal = (b"thedarkcolour/kotlinforforge/", b"dev/nyon/klf/", b"net/fabricmc/",
               b"com/terraformersmc/", b"net/minecraftforge/" if neo else b"net/neoforged/")
    for name in jar.namelist():
        if not name.endswith(".class"):
            continue
        if not name.startswith(halo.PACKAGE + "/"):
            raise ValueError(f"unexpected bundled class in FML jar: {name}")
        body = jar.read(name)
        if official and re.search(rb"[mf]_[0-9]+_", body):
            raise ValueError(f"SRG member in official-name jar: {name}")
        if any(lib in body for lib in illegal):
            raise ValueError(f"foreign loader reference in {name}")


QUEUED = {"queued", "queued-setup"}


def check_render_hooks(profile, world, player, *, neo=False, forge=None):
    # These are the remapped @Mixin owners and @Inject target strings. 1.21.2+
    # split block-entity rendering and have two render overloads; only hook the typed one.
    if profile in QUEUED:
        # Both FML loaders iterate section meshes in the frustum-aware overload.
        render = ("extractVisibleBlockEntities(Lnet/minecraft/client/Camera;"
                  "FLnet/minecraft/client/renderer/state/LevelRenderState;"
                  "Lnet/minecraft/client/renderer/culling/Frustum;)V")
        getter, method = "getRenderableBlockEntities", "submit"
    elif profile == "entity-120" and (neo or forge == "official"):
        render, getter, method = "renderLevel", "getRenderableBlockEntities", "render"
    elif profile == "entity-120":
        render, getter, method = "m_109599_", ("m_293674_" if forge == "srg" else "m_112773_"), "m_7392_"
    elif profile in {"entity", "state", "pipeline", "pipeline-fog"}:
        render = "renderLevel" if profile == "entity" else "renderBlockEntities"
        getter, method = "getRenderableBlockEntities", "render"
    else:
        raise ValueError("unknown FML render profile")
    chunk = ("ChunkRenderDispatcher$CompiledChunk" if profile == "entity-120" and not neo and not forge
             else "SectionRenderDispatcher$CompiledSection")
    if profile in QUEUED or profile == "pipeline-fog":
        chunk = "SectionMesh"
    target = f"Lnet/minecraft/client/renderer/chunk/{chunk};{getter}()Ljava/util/List;"
    if render.encode() not in world or target.encode() not in world:
        raise ValueError("wrong FML world mixin namespace")
    state = profile not in {"entity", "entity-120"}
    owner = "LivingEntityRenderer" if state else "player/PlayerRenderer"
    param = "renderer/entity/state/LivingEntityRenderState;" if state else "player/AbstractClientPlayer;FF"
    output = ("SubmitNodeCollector;Lnet/minecraft/client/renderer/state/CameraRenderState;" if profile in QUEUED
              else "MultiBufferSource;I")
    signature = (f"{method}(Lnet/minecraft/client/{param}Lcom/mojang/blaze3d/vertex/PoseStack;"
                 f"Lnet/minecraft/client/renderer/{output})V")
    if f"Lnet/minecraft/client/renderer/entity/{owner};".encode() not in player or signature.encode() not in player:
        raise ValueError("wrong FML player mixin overload")


def check_forge_events(bus, body, *, modern=False):
    common = (b"EntityRenderersEvent$RegisterRenderers", b"registerBlockEntityRenderer",
              b"EntityJoinLevelEvent", b"ClientPlayerNetworkEvent$LoggingOut")
    classic = (b"getModEventBus", b"IEventBus", b"TickEvent$Phase")
    typed = (b"ClientTickEvent$Post", b"bus/CancellableEventBus")
    if modern:
        if bus != "typed" or b"getModBusGroup" in body or b"bus/EventBus;" not in body:
            raise ValueError("wrong Forge global render bus")
    else:
        typed += (b"getModBusGroup",)
    expected, other = (typed, classic) if bus == "typed" else (classic, typed)
    if (bus not in {"classic", "typed"} or not all(token in body for token in common + expected)
            or any(token in body for token in other + (b"java/util/function/Predicate",))):
        raise ValueError("wrong Forge event bus registration")


def check_forge_stage(bootstrap, client):
    # Forge 49 exposes the current stack. 50/52 pass the view rotation instead.
    pose = b"Lcom/mojang/blaze3d/vertex/PoseStack;"
    matrix = b"Lorg/joml/Matrix4f;" if bootstrap == "official" else pose
    if (bootstrap not in {"srg", "official"} or b"AFTER_ENTITIES" not in client
            or b"()" + matrix not in client or b"(" + matrix + b")" + pose not in client
            or b"renderCachedBeacons" not in client):
        raise ValueError("wrong Forge beacon stage or stack adapter")


def check_forge_pass(body):
    # Validate the production handler, not just a source-level method name.
    handler = ("(" + forge_client.PASS_ARGS
               + "Lorg/spongepowered/asm/mixin/injection/callback/CallbackInfoReturnable;)V")
    if not all(token in body for token in (b"Lnet/minecraft/client/renderer/LevelRenderer;",
                                           b"renderBlockEntities", b"HEAD", handler.encode(),
                                           b"renderCachedBeacons", b"BufferedBeaconsKt")):
        raise ValueError("wrong Forge block entity pass")


def check_level_stage(stage, listener, queued_world=None):
    event = b"net/neoforged/neoforge/client/event/RenderLevelStageEvent"
    if stage == "queued":
        # The queue must be submitted exactly once, not again via AfterEntities.
        if (b"/event/RenderLevelStageEvent" in listener or b"registerBlockEntityRenderer" not in listener
                or b"renderCachedBeacons" in listener):
            raise ValueError("wrong queued beacon registration")
        callback = (b"(Lcom/mojang/blaze3d/vertex/PoseStack;Lnet/minecraft/client/renderer/state/LevelRenderState;"
                    b"Lnet/minecraft/client/renderer/SubmitNodeStorage;"
                    b"Lorg/spongepowered/asm/mixin/injection/callback/CallbackInfo;)V")
        if (not queued_world or b"submitBlockEntities" not in queued_world or callback not in queued_world
                or b"ClientCacheBeaconsRenderer" not in queued_world):
            raise ValueError("wrong queued beacon submission")
        return
    if queued_world is not None:
        raise ValueError("unexpected queued world mixin")
    if stage == "enum":
        markers = (event + b"$Stage;", b"AFTER_ENTITIES")
    elif stage == "typed":
        markers = (b"(L" + event + b"$AfterEntities;)V",)
    else:
        raise ValueError("unknown NeoForge level stage")
    if b"renderCachedBeacons" not in listener or not all(m in listener for m in markers):
        raise ValueError("wrong NeoForge beacon stage")


def check_pipeline(profile, fog, rules):
    owner = "public net.minecraft.client.renderer.RenderPipelines "
    pipeline = "Lcom/mojang/blaze3d/pipeline/RenderPipeline;"
    if (owner + "DEBUG_FILLED_SNIPPET" not in rules
            or f"{owner}register({pipeline}){pipeline}" not in rules):
        raise ValueError("missing render pipeline access transformer")
    if profile == "pipeline-fog" or profile in QUEUED:
        renderer = b"Lnet/minecraft/client/renderer/fog/FogRenderer;"
        distance = b"I" if profile == "queued-setup" else b"IZ"
        method = (b"setupFog(Lnet/minecraft/client/Camera;" + distance + b"Lnet/minecraft/client/DeltaTracker;"
                  b"FLnet/minecraft/client/multiplayer/ClientLevel;)Lorg/joml/Vector4f;")
    else:
        renderer, method = b"Lnet/minecraft/client/renderer/FogRenderer;", b"setupFog"
    if renderer not in fog or method not in fog:
        raise ValueError("wrong FML fog mixin target")


def bundles_extras(target):
    return target["family"] == "forge-yarn"


def check_neo_host(target, entry, listener, host):
    early = halo.neo_host(target) == "fml2"
    if early and (int.from_bytes(entry[6:8], "big") != 61 or b"FMLEnvironment" not in entry
                  or b"CLIENT" not in entry):
        raise ValueError("expected a Java 17 client guard on NeoForge FML 2")
    classic = (b"TickEvent$ClientTickEvent", b"TickEvent$Phase", b"ConfigScreenHandler$ConfigScreenFactory")
    current = (b"ClientTickEvent$Post", b"client/gui/IConfigScreenFactory")
    expected, forbidden = (classic, current) if early else (current, classic)
    if (not all(x in host for x in expected) or any(x in host for x in forbidden)
            or not all(x in listener and x in host for x in (b"onNeoClientTick", b"registerNeoConfigScreen"))):
        raise ValueError("wrong NeoForge tick or config screen hook")


def inspect_binary(path, version, target, props):
    neo = target["loader"] == "neoforge"
    modern = target["family"] in halo.FML_MODERN
    descriptor_name = descriptor_path(target)
    pkg = halo.PACKAGE
    if version != f"{props['mod_version']}+{target['minecraft']}+{target['loader']}":
        raise ValueError("wrong FML binary version")
    with zipfile.ZipFile(path) as jar:
        files = set(jar.namelist())
        required = {descriptor_name, AT, MIXINS, halo.UI_MARKER,
                    "assets/blue-archive-halo/lang/zh_cn.json", "assets/blue-archive-halo/icon.png",
                    "assets/blue-archive-halo/textures/pure_white.png",
                    *(f"{pkg}/{cls}.class" for cls in ("Entry", "HaloMod", "Client", "GuiEntry", "config/RingShare",
                                                        "render/BeaconHaloRenderer",
                                                        "ModernClientKt" if modern else "FmlClientKt"))}
        forbidden = {FORGE_TOML if descriptor_name == NEO_TOML else NEO_TOML, "fabric.mod.json", "bahalo.accesswidener",
                     halo.LEGACY_MARKER, f"{pkg}/ModMenuEntry.class"}
        if (not required <= files or forbidden & files or len(files) != len(jar.namelist()) or jar.testzip()
                or any(n.startswith(("test/", "META-INF/services/io.github.u2894638479.kotlinmcui.")) for n in files)):
            raise ValueError("missing, duplicate, corrupt or foreign FML entries")
        descriptor(tomllib.loads(jar.read(descriptor_name).decode()), target, props)
        if jar.read(halo.UI_MARKER).decode().split() != [pkg.replace("/", ".") + ".GuiEntry", "client"]:
            raise ValueError("wrong KotlinMCUI GUI entry")
        check_classes(jar, neo, official=target.get("forgeBootstrap") == "official")
        entry = jar.read(f"{pkg}/HaloMod.class")
        ctor = (b"(Lnet/neoforged/bus/api/IEventBus;)V" if neo else
                b"(Lnet/minecraftforge/fml/javafmlmod/FMLJavaModLoadingContext;)V")
        if ctor not in entry:
            raise ValueError("missing native JavaFML constructor")
        annotation = b"net/neoforged/fml/common/Mod;" if neo else b"net/minecraftforge/fml/common/Mod;"
        if annotation not in entry or MOD_ID.encode() not in entry:
            raise ValueError("wrong FML entry annotation")
        mixins = json.loads(jar.read(MIXINS), object_pairs_hook=halo.unique)
        if not mixins.get("minVersion"):
            raise ValueError("missing FML mixin minimum version")
        names = list(mixins["client"])
        forge_pass = not neo and target.get("levelStage") == "pass"
        if (FORGE_PASS in files) != forge_pass:
            raise ValueError("mismatched Forge block entity mixin registration")
        if forge_pass:
            extra = json.loads(jar.read(FORGE_PASS), object_pairs_hook=halo.unique)
            if (extra.get("package") != mixins["package"] or extra.get("required") is not True
                    or extra.get("client") != ["BeaconPassMixin"] or not extra.get("minVersion")):
                raise ValueError("incorrect Forge block entity mixin config")
            names.extend(extra["client"])
        declared = {f"{pkg}/mixin/{cls}.class" for cls in names}
        if (mixins["package"] != pkg.replace("/", ".") + ".mixin" or not names or len(names) != len(declared)
                or {n for n in files if n.startswith(f"{pkg}/mixin/") and n.endswith(".class")} != declared):
            raise ValueError("incomplete FML mixin set")
        if not neo:
            if ("pack.mcmeta" not in files or json.loads(jar.read("pack.mcmeta"), object_pairs_hook=halo.unique)
                    != {"pack": {"description": "Blue Archive Halo resources", **target["forgePack"]}}):
                raise ValueError("missing or wrong Forge pack metadata")
            manifest = jar.read("META-INF/MANIFEST.MF").decode().replace("\r\n ", "")
            configs = [line for line in manifest.splitlines() if line.startswith("MixinConfigs:")]
            expected = f"MixinConfigs: {MIXINS}" + ("," + FORGE_PASS if forge_pass else "")
            if configs != [expected]:
                raise ValueError("missing Forge mixin registration")
        bundled = {name for name in files if name.endswith(".jar")}
        if not bundles_extras(target):
            if bundled or "META-INF/jarjar/metadata.json" in files:
                raise ValueError("unexpected nested jars in native build")
        else:
            metadata = json.loads(jar.read("META-INF/jarjar/metadata.json"), object_pairs_hook=halo.unique)
            extras = [dep for dep in metadata["jars"] if dep["identifier"] ==
                      {"group": "io.github.llamalad7", "artifact": "mixinextras-forge"}]
            if len(extras) != 1 or len(metadata["jars"]) != 1 or bundled != {extras[0]["path"]}:
                raise ValueError("Forge needs its bundled MixinExtras")
            with zipfile.ZipFile(io.BytesIO(jar.read(extras[0]["path"]))) as nested:
                inner = json.loads(nested.read("META-INF/jarjar/metadata.json"))["jars"]
                if len(inner) != 1:
                    raise ValueError("invalid MixinExtras runtime")
                with zipfile.ZipFile(io.BytesIO(nested.read(inner[0]["path"]))) as runtime:
                    if "com/llamalad7/mixinextras/injector/ModifyExpressionValue.class" not in runtime.namelist():
                        raise ValueError("missing bundled ModifyExpressionValue")
        listener = jar.read(f"{pkg}/Client.class")
        # Older builds registered the events and menu inline. FML 2 has never used that layout.
        host = f"{pkg}/NeoHostKt.class"
        if neo and (halo.neo_host(target) == "fml2" or host in files or b"onNeoClientTick" in listener):
            if host not in files:
                raise ValueError("missing NeoForge host")
            check_neo_host(target, entry, listener, jar.read(host))
        events = f"{pkg}/ForgeEventsKt.class"
        stage = f"{pkg}/BeaconStageKt.class"
        bootstrap = target.get("forgeBootstrap")
        if not neo and (bootstrap or events in files or b"registerForgeEvents" in listener):
            if events not in files or stage not in files or b"registerForgeEvents" not in listener:
                raise ValueError("incomplete Forge events")
            body = jar.read(events) + jar.read(stage)
            bridge = f"{pkg}/RenderBusKt.class"
            if bridge in files:
                body += jar.read(bridge)
            check_forge_events(halo.forge_bus(target), body, modern=modern)
        if modern:
            import fml_modern
            rules = jar.read(AT).decode().splitlines()
            check_beam_rule("queued", rules)
            fml_modern.check_jar(jar, target, rules)
            return
        # Loom statically remaps these injectors; a class file alone isn't evidence
        # that the strings embedded in its annotations were remapped.
        if bootstrap:
            if forge_pass:
                check_forge_pass(jar.read(f"{pkg}/mixin/BeaconPassMixin.class"))
            elif target.get("levelStage") == "event":
                check_forge_stage(bootstrap, jar.read(f"{pkg}/BeaconStageKt.class"))
            expected = 65 if bootstrap == "official" else 61
            if int.from_bytes(entry[6:8], "big") != expected:
                raise ValueError("incorrect Forge Java version")
        check_render_hooks(target["renderHook"], jar.read(f"{pkg}/mixin/WorldRendererMixin.class"),
                           jar.read(f"{pkg}/mixin/PlayerEntityRendererMixin.class"), neo=neo, forge=bootstrap)
        # alpha.20 registered both loaders' event listeners directly in Client.
        if stage in files or b"registerBeaconStage" in listener or bootstrap:
            if stage not in files or b"registerBeaconStage" not in listener:
                raise ValueError("incomplete FML beacon stage registration")
            listener = jar.read(stage)
        queued = f"{pkg}/mixin/QueuedWorldMixin.class"
        if ((target["renderHook"] in QUEUED) != (target.get("levelStage") == "queued")
                or (queued in files) != (target["renderHook"] in QUEUED)):
            raise ValueError("wrong FML render stage for profile")
        if neo or queued in files:
            check_level_stage(target.get("levelStage", "enum"), listener, jar.read(queued) if queued in files else None)
        rules = jar.read(AT).decode().splitlines()
        profile = target["renderHook"]
        if profile in QUEUED or profile in {"pipeline", "pipeline-fog"}:
            check_pipeline(profile, jar.read(f"{pkg}/mixin/BackgroundRendererMixin.class"), rules)
        check_beam_rule(profile, rules, official=neo or bootstrap == "official")


def check_beam_rule(profile, rules, *, official=False):
    owner = "public net.minecraft.client.renderer.blockentity.BeaconRenderer "
    if profile in QUEUED:
        beam, output, args = "submitBeaconBeam", "SubmitNodeCollector", "FFIII"
    elif profile == "entity-120":
        beam, output, args = "renderBeaconBeam" if official else "m_112176_", "MultiBufferSource", "FJII[F"
    else:
        beam, output = "renderBeaconBeam", "MultiBufferSource"
        args = "FFJIII" if profile in {"pipeline", "pipeline-fog"} else "FJIII"
    if (f"{owner}{beam}(Lcom/mojang/blaze3d/vertex/PoseStack;"
            f"Lnet/minecraft/client/renderer/{output};{args})V") not in rules:
        raise ValueError("wrong beacon access transformer")


# Production evidence is local-only. A successful smoke test never grants release approval.
EDIT_SHOTS = ("entries", "before", "edited", "preview")
MODES = {"edit": "full", "full": "full", "headless": "bare", "direct": "direct",
         "iris-off": "iris-off", "shader": "shader"}


def proof(folder, mode, pack):
    """Rehash the installed jars, logs, saved config, screenshots and shader, not case.json alone."""
    if mode not in MODES or bool(pack) != (mode == "shader"):
        raise ValueError("Invalid FML smoke profile")
    if pack and (not isinstance(pack, str) or "/" in pack or "\\" in pack or not pack.lower().endswith(".zip")):
        raise ValueError("Invalid shader name")
    mods = halo_isolated.hashes(folder)
    spec = json.loads((folder / "isolated.json").read_bytes())
    if spec["mods"] != mods or f"-Dhalo.mode={mode}" not in spec["args"]:
        raise ValueError("FML installed jars or profile differ from the isolated launch")
    if pack and f"-Dhalo.pack={pack}" not in spec["args"]:
        raise ValueError("FML shader differs from the isolated launch")
    files = ["run.log", "config/blue-archive-halo-config.json", "screenshots/player.png", "screenshots/beacon.png"]
    if MODES[mode] == "full":
        files.append("screenshots/ui.png")
    if mode == "edit":
        files.extend(f"screenshots/{name}.png" for name in EDIT_SHOTS)
    if pack:
        files.append("shaderpacks/" + pack)
    result = {"mods/" + name: sha for name, sha in mods.items()}
    for rel in files:
        path = folder / rel
        if not path.stat().st_size:
            raise ValueError("Empty FML evidence: " + rel)
        with path.open("rb") as stream:
            result[rel] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result
