"""Official-name 26.x: verify the shipped mixins and the patched game they target."""
import os
import re
import subprocess
from pathlib import Path

import halo


POSE = "Lcom/mojang/blaze3d/vertex/PoseStack;"
COLLECTOR = "Lnet/minecraft/client/renderer/SubmitNodeCollector;"
CALLBACK = "Lorg/spongepowered/asm/mixin/injection/callback/CallbackInfo;"
PLAYER = ("(Lnet/minecraft/client/renderer/entity/state/LivingEntityRenderState;" + POSE + COLLECTOR
          + "Lnet/minecraft/client/renderer/state/level/CameraRenderState;)V")
FOG = ("Lnet/minecraft/client/renderer/fog/FogRenderer;setupFog(Lnet/minecraft/client/Camera;"
       "ILnet/minecraft/client/DeltaTracker;FLnet/minecraft/client/multiplayer/ClientLevel;)"
       "Lnet/minecraft/client/renderer/fog/FogData;")


def signatures(adapter, *, forge=False):
    if adapter not in {"26.1", "26.2"}:
        raise ValueError("unreviewed FML render adapter")
    output = COLLECTOR if adapter == "26.2" else "Lnet/minecraft/client/renderer/SubmitNodeStorage;"
    world = f"({POSE}Lnet/minecraft/client/renderer/state/level/LevelRenderState;{output})V"
    setup = ("(Lcom/mojang/blaze3d/pipeline/RenderPipeline;Ljava/util/Map;ZZ"
             "Lnet/minecraft/client/renderer/rendertype/LayeringTransform;"
             "Lnet/minecraft/client/renderer/rendertype/OutputTarget;"
             "Lnet/minecraft/client/renderer/rendertype/TextureTransform;"
             "Lnet/minecraft/client/renderer/rendertype/RenderSetup$OutlineProperty;ZZ"
             + ("I" if adapter == "26.1" else "")
             + ("Ljava/util/Map;" if forge and adapter == "26.1" else "") + ")V")
    return world, setup


def check_jar(jar, target, rules):
    pkg = halo.PACKAGE
    adapter = target["adapter"]
    forge = target["loader"] == "forge"
    world, _ = signatures(adapter, forge=forge)
    dist = "net/minecraftforge" if forge else "net/neoforged"
    checks = {
        "HaloMod": (f"L{dist}/api/distmarker/Dist;", "CLIENT"),
        "Client": ("registerBeaconStage",),
        "BeaconStageKt": ("registerBlockEntityRenderer",),
        "mixin/LevelRendererMixin": ("submitBlockEntities", world[:-2] + CALLBACK + ")V", "ClientCacheBeaconsRenderer"),
        "mixin/LivingEntityRendererMixin": ("submit" + PLAYER,),
        "mixin/RenderSetupMixin": ("<init>", "(" + CALLBACK + ")V", "modifyRenderSetup", "textures",
                                   "Lorg/spongepowered/asm/mixin/Shadow;", "RETURN"),
        "mixin/GameRendererMixin": ("extractCamera", FOG),
    }
    for cls, markers in checks.items():
        body = jar.read(f"{pkg}/{cls}.class")
        if int.from_bytes(body[6:8], "big") != 69 or not all(s.encode() in body for s in markers):
            raise ValueError(f"wrong Java 25 entry or mixin: {cls}")
        if b"RenderLevelStageEvent" in body:
            raise ValueError("unexpected second world pass")
    beacon = "public net.minecraft.world.level.block.entity.BeaconBlockEntity "
    expected = {beacon + "levels", beacon + "updateBase(Lnet/minecraft/world/level/Level;III)I",
                "public net.minecraft.client.renderer.rendertype.RenderSetup$TextureBinding",
                "public-f net.minecraft.client.renderer.rendertype.RenderSetup pipeline",
                "public net.minecraft.client.gui.Hud isHidden" if adapter == "26.2" else
                "public net.minecraft.client.renderer.RenderPipelines BEACON_BEAM_SNIPPET"}
    if not expected.issubset(rules):
        raise ValueError("incomplete modern access transformer")


def check_game(root, name, target):
    """Inspect the patched compile artifact, not just constants in the mod jar."""
    if target["loader"] == "forge":
        version = target["minecraft"] + "-" + target["loaderVersion"]
        game = (root / halo.BUILDS[target["family"]] / ".gradle/mavenizer/repo/net/minecraftforge/forge"
                / version / f"forge-{version}.jar")
    else:
        game = root / "build/targets" / name / "moddev/artifacts" / f"minecraft-patched-{target['loaderVersion']}.jar"
    check_patched(game, name, target)


def check_patched(game, name, target):
    world, setup = signatures(target["adapter"], forge=target["loader"] == "forge")
    methods = {"LevelRenderer": ("submitBlockEntities", world),
               "rendertype.RenderSetup": ("net.minecraft.client.renderer.rendertype.RenderSetup", setup),
               "entity.LivingEntityRenderer": ("submit", PLAYER),
               "blockentity.BeaconRenderer": ("submitBeaconBeam", f"({POSE}{COLLECTOR}FFIII)V"),
               "GameRenderer": ("extractCamera", "(Lnet/minecraft/client/DeltaTracker;FF)V")}
    java_home = os.environ.get("JAVA_HOME")
    javap = str(Path(java_home) / "bin/javap") if java_home else "javap"
    for owner, (method, descriptor) in methods.items():
        cmd = [javap, "-p", "-s", "-classpath", str(game)]
        if owner == "GameRenderer":
            cmd.append("-c")
        result = subprocess.run([*cmd, "net.minecraft.client.renderer." + owner], capture_output=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
        text = result.stdout.decode(errors="replace").replace("\r", "")
        # Match a declaration and its own descriptor, not a bridge method or a call site.
        match = re.search(r"(?m)^  [^ \n][^\n]* " + re.escape(method) + r"\([^\n]*\);\n    descriptor: "
                          + re.escape(descriptor) + r"$", text)
        if not match:
            raise ValueError(f"{name}: patched {owner}.{method} signature changed")
        if owner == "rendertype.RenderSetup":
            if (not re.search(r" textures;\n    descriptor: Ljava/util/Map;", text)
                    or len(re.findall(r"(?m)^  [^ \n][^\n]* " + re.escape(method) + r"\(", text)) != 1):
                raise ValueError(f"{name}: expected one RenderSetup constructor and its textures map")
        if owner == "GameRenderer":
            code = text[match.end():].split("\n\n", 1)[0]
            call = FOG[1:].replace(";setupFog(", ".setupFog:(")
            if code.count(call) != 1:
                raise ValueError(f"{name}: expected one fog setup call inside extractCamera")
    print(f"Checked patched Minecraft render targets: {name}")
