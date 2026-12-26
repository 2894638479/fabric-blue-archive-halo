"""Verify the production ForgeBootstrap client, not the SRG development jar."""
import os
from pathlib import Path
import re
import subprocess


POSE = "Lcom/mojang/blaze3d/vertex/PoseStack;"
MATRIX = "Lorg/joml/Matrix4f;"
BUFFER = "Lnet/minecraft/client/renderer/MultiBufferSource;"
IMMEDIATE = "Lnet/minecraft/client/renderer/MultiBufferSource$BufferSource;"
CAMERA = "Lnet/minecraft/client/Camera;"
FRUSTUM = "Lnet/minecraft/client/renderer/culling/Frustum;"
STATE = "Lnet/minecraft/client/renderer/entity/state/LivingEntityRenderState;"
LEVEL = "Lnet/minecraft/client/renderer/state/LevelRenderState;"
CAMERA_STATE = "Lnet/minecraft/client/renderer/state/CameraRenderState;"
COLLECTOR = "Lnet/minecraft/client/renderer/SubmitNodeCollector;"
STORAGE = "Lnet/minecraft/client/renderer/SubmitNodeStorage;"
PASS_ARGS = POSE + IMMEDIATE * 2 + CAMERA + "F" + FRUSTUM
STATE_FOG = ("(" + CAMERA + "Lnet/minecraft/client/renderer/FogRenderer$FogMode;"
             "Lorg/joml/Vector4f;FZF)Lnet/minecraft/client/renderer/FogParameters;")
PIPELINE = "Lcom/mojang/blaze3d/pipeline/RenderPipeline;"
FOG = "Lnet/minecraft/client/DeltaTracker;FLnet/minecraft/client/multiplayer/ClientLevel;)Lorg/joml/Vector4f;"
STAGE = "net/minecraftforge/client/event/RenderLevelStageEvent$Stage"


def check(client, target):
    java_home = os.environ.get("JAVA_HOME")
    javap = str(Path(java_home) / "bin/javap") if java_home else "javap"
    player = "entity.LivingEntityRenderer" if target["levelStage"] != "event" else "entity.player.PlayerRenderer"
    profile = target["renderHook"]
    fog = "fog.FogRenderer" if profile in {"pipeline-fog", "queued", "queued-setup"} else "FogRenderer"
    classes = ["net.minecraft.client.renderer." + name for name in
               ("LevelRenderer", player, "blockentity.BeaconRenderer", fog)]
    if profile in {"pipeline", "pipeline-fog", "queued", "queued-setup"}:
        classes.append("net.minecraft.client.renderer.RenderPipelines")
    result = subprocess.run([javap, "-p", "-s", "-c", "-classpath", str(client), *classes],
                            capture_output=True, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    validate(result.stdout.decode(errors="replace").replace("\r", ""), target)


def validate(text, target):
    official = target["forgeBootstrap"] == "official"
    world, getter, player, beam, fog = (("renderLevel", "getRenderableBlockEntities", "render",
                                       "renderBeaconBeam", "setupFog") if official else
                                      ("m_109599_", "m_293674_", "m_7392_", "m_112176_", "m_234172_"))

    def method(name, descriptor=None):
        suffix = re.escape(descriptor) if descriptor else r"[^\n]+"
        matches = list(re.finditer(r"(?m)^  [^ \n][^\n]* " + name + r"\([^\n]*\);\n    descriptor: "
                                   + suffix + r"$", text))
        if len(matches) != 1:
            raise ValueError(f"Forge client: expected one {name} overload")
        return text[matches[0].end():].split("\n\n", 1)[0]

    profile = target["renderHook"]
    queued = target["levelStage"] == "queued"
    mesh = "SectionMesh" if queued or profile == "pipeline-fog" else "SectionRenderDispatcher$CompiledSection"
    section = "net/minecraft/client/renderer/chunk/" + mesh + "." + getter + ":()Ljava/util/List;"
    if queued or profile in {"pipeline", "pipeline-fog"}:
        method("register", "(" + PIPELINE + ")" + PIPELINE)
        if "RenderPipeline$Snippet DEBUG_FILLED_SNIPPET;" not in text:
            raise ValueError("Forge client: missing position/color pipeline snippet")

    if queued:
        extract = "(" + CAMERA + "F" + LEVEL + FRUSTUM + ")V"
        submit = "(" + POSE + LEVEL + STORAGE + ")V"
        call = "// Method submitBlockEntities:" + submit
        caller = text.partition(call)[0].rsplit("\n\n", 1)[-1]
        if (method(world).count("// Method extractVisibleBlockEntities:" + extract) != 1
                or method("extractVisibleBlockEntities", extract).count(section) != 1
                or text.count(call) != 1 or "// Method submitEntities:" not in caller):
            raise ValueError("Forge client: changed queued extraction or submission")
        method("submitBlockEntities", submit)
        method("submit", "(" + STATE + POSE + COLLECTOR + CAMERA_STATE + ")V")
        method("submitBeaconBeam", "(" + POSE + COLLECTOR + "FFIII)V")
        method(fog, "(" + CAMERA + ("I" if profile == "queued-setup" else "IZ") + FOG)
        return

    if target["levelStage"] == "pass":
        # Forge replaces vanilla's void method with a frustum-aware outline pass.
        # Both the cache injection and chunk filter must target this same method.
        signature = "(" + PASS_ARGS + ")Z"
        call = "// Method renderBlockEntities:" + signature
        caller = text.partition(call)[0].rsplit("\n\n", 1)[-1]
        if (text.count(call) != 1 or "// Method renderEntities:" not in caller
                or method("renderBlockEntities", signature).count(section) != 1):
            raise ValueError("Forge client: changed block entity pass or section filter")
        method("render", "(" + STATE + POSE + BUFFER + "I)V")
        args = "FJIII" if profile == "state" else "FFJIII"
        method(beam, "(" + POSE + BUFFER + args + ")V")
        method(fog, "(" + CAMERA + "IZ" + FOG if profile == "pipeline-fog" else STATE_FOG)
        return

    code = method(world)
    stage = STAGE + ".AFTER_ENTITIES:"
    stack = MATRIX if official else POSE
    dispatch = STAGE + ".dispatch:(Lnet/minecraft/client/renderer/LevelRenderer;" + stack + MATRIX
    if code.count(stage) != 1 or code.count(section) != 1 or code.index(stage) >= code.index(section):
        raise ValueError("Forge client: unexpected entity / block entity order")
    hook = code.split(stage, 1)[1].split(section, 1)[0]
    if hook.count(dispatch) != 1:
        raise ValueError("Forge client: changed AFTER_ENTITIES signature")
    # 50/52 dispatch the view rotation twice. Do not assume this if a patch
    # starts passing two different transforms or a mutable stack instead.
    if official and not re.search(r"aload_0\s+\d+: aload\s+(\d+)\s+\d+: aload\s+\1\b", hook.split(dispatch)[0]):
        raise ValueError("Forge client: review the view matrix passed to AFTER_ENTITIES")
    method(player, "(Lnet/minecraft/client/player/AbstractClientPlayer;FF" + POSE + BUFFER + "I)V")
    rgb = "FJII[F" if target["renderHook"] == "entity-120" else "FJIII"
    method(beam, "(" + POSE + BUFFER + rgb + ")V")
    method(fog, "(Lnet/minecraft/client/Camera;Lnet/minecraft/client/renderer/FogRenderer$FogMode;FZF)V")
