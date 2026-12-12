package io.github.u2894638479.bahalo

import com.mojang.blaze3d.GpuFormat
import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.pipeline.DepthStencilState
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.platform.CompareOp
import com.mojang.blaze3d.vertex.PoseStack
import com.mojang.blaze3d.vertex.VertexConsumer
import io.github.u2894638479.bahalo.config.Config
import net.fabricmc.loader.api.FabricLoader
import net.minecraft.client.Minecraft
import net.minecraft.client.renderer.RenderPipelines
import net.minecraft.client.renderer.rendertype.RenderSetup
import net.minecraft.world.level.block.entity.BlockEntityTypes
import java.util.Optional

internal val haloBeaconType get() = BlockEntityTypes.BEACON
internal const val haloUsesQuads = true

internal fun VertexConsumer.haloVertex(pose: PoseStack.Pose, x: Float, y: Float, z: Float, argb: Int) {
    // Vanilla beacon BLOCK format; sample the centre of our solid white texture.
    addVertex(pose, x, y, z).setColor(argb).setUv(0.5f, 0.5f)
        .setLight(0xF000F0).setNormal(pose, 0f, 1f, 0f)
}

internal var Minecraft.haloHudHidden: Boolean
    get() = gui.hud.isHidden
    set(value) { gui.hud.isHidden = value }

internal fun RenderSetup.configureHaloPipeline() {
    val config = Config.instance.special
    if (config.transparency && config.depthWrite) return
    // Iris maps the vanilla pipeline object, not arbitrary pipelines built from its snippet.
    // Keep its mapping even if the user previously selected legacy blend/mask overrides.
    if (FabricLoader.getInstance().isModLoaded("iris")) return
    val blend = if (config.transparency) BlendFunction.TRANSLUCENT else BlendFunction.GLINT
    val colorMask = if (config.depthWrite) ColorTargetState.WRITE_ALL else ColorTargetState.WRITE_COLOR
    pipeline = RenderPipeline.builder(RenderPipelines.BEACON_BEAM_SNIPPET)
        .withLocation("pipeline/bahalo")
        .withDepthStencilState(DepthStencilState(CompareOp.GREATER_THAN_OR_EQUAL, false))
        .withColorTargetState(ColorTargetState(Optional.of(blend), GpuFormat.RGBA8_UNORM, colorMask))
        .build()
}
