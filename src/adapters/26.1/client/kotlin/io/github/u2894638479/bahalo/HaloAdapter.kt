package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.vertex.DefaultVertexFormat
import com.mojang.blaze3d.vertex.PoseStack
import com.mojang.blaze3d.vertex.VertexConsumer
import com.mojang.blaze3d.vertex.VertexFormat.Mode
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.Minecraft
import net.minecraft.client.renderer.rendertype.RenderSetup
import net.minecraft.world.level.block.entity.BlockEntityType
import java.util.Optional

internal val haloBeaconType get() = BlockEntityType.BEACON
internal const val haloUsesQuads = false

internal fun VertexConsumer.haloVertex(pose: PoseStack.Pose, x: Float, y: Float, z: Float, argb: Int) {
    addVertex(pose, x, y, z).setColor(argb)
}

internal var Minecraft.haloHudHidden: Boolean
    get() = options.hideGui
    set(value) { options.hideGui = value }

internal fun RenderSetup.configureHaloPipeline() {
    pipeline.vertexFormat = DefaultVertexFormat.POSITION_COLOR
    pipeline.vertexFormatMode = Mode.TRIANGLE_STRIP
    pipeline.cull = true
    useLightmap = false
    val config = Config.instance.special
    val biFunction = if(config.transparency) BlendFunction.TRANSLUCENT else BlendFunction.GLINT
    val colorMask = if(config.depthWrite) ColorTargetState.WRITE_ALL else ColorTargetState.WRITE_COLOR
    pipeline.colorTargetState = ColorTargetState(Optional.of(biFunction),colorMask)
}
