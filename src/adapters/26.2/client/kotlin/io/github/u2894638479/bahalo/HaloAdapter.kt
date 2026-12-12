package io.github.u2894638479.bahalo

import com.mojang.blaze3d.GpuFormat
import com.mojang.blaze3d.PrimitiveTopology
import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.pipeline.DepthStencilState
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.platform.CompareOp
import com.mojang.blaze3d.vertex.DefaultVertexFormat
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.Minecraft
import net.minecraft.client.renderer.RenderPipelines
import net.minecraft.client.renderer.rendertype.RenderSetup
import net.minecraft.world.level.block.entity.BlockEntityTypes
import java.util.Optional

internal val haloBeaconType get() = BlockEntityTypes.BEACON

internal var Minecraft.haloHudHidden: Boolean
    get() = gui.hud.isHidden
    set(value) { gui.hud.isHidden = value }

internal fun RenderSetup.configureHaloPipeline() {
    pipeline = RenderPipeline.builder(RenderPipelines.BEACON_BEAM_SNIPPET)
        .withLocation("pipeline/bahalo")
        .withDepthStencilState(DepthStencilState(CompareOp.GREATER_THAN_OR_EQUAL, false))
        .build()
    pipeline.vertexFormatPerBuffer[0] = DefaultVertexFormat.POSITION_COLOR
    pipeline.primitiveTopology = PrimitiveTopology.TRIANGLE_STRIP
    pipeline.cull = true
    useLightmap = false
    sortOnUpload = false
    val config = Config.instance.special
    val biFunction = if(config.transparency) BlendFunction.TRANSLUCENT else BlendFunction.GLINT
    val colorMask = if(config.depthWrite) ColorTargetState.WRITE_ALL else ColorTargetState.WRITE_COLOR
    pipeline.colorTargetStates = arrayOf(ColorTargetState(Optional.of(biFunction), GpuFormat.RGBA8_UNORM,colorMask))
}
