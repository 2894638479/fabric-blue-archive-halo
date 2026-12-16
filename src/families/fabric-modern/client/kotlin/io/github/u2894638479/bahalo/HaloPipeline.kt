package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.vertex.PoseStack
import com.mojang.blaze3d.vertex.VertexConsumer
import io.github.u2894638479.bahalo.config.Config
import net.fabricmc.loader.api.FabricLoader
import net.minecraft.client.renderer.rendertype.RenderSetup

internal fun VertexConsumer.haloVertex(pose: PoseStack.Pose, x: Float, y: Float, z: Float, argb: Int) {
    // Match vanilla's beacon BLOCK vertex format, including its fullbright light and normal.
    addVertex(pose, x, y, z).setColor(argb).setUv(0.5f, 0.5f)
        .setLight(0xF000F0).setNormal(pose, 0f, 1f, 0f)
}

internal fun RenderSetup.configureHaloPipeline() {
    val config = Config.instance.special
    if (config.transparency && config.depthWrite) return
    // Iris maps the vanilla pipeline object, so don't replace it with a custom one.
    if (FabricLoader.getInstance().isModLoaded("iris")) return
    val blend = if (config.transparency) BlendFunction.TRANSLUCENT else BlendFunction.GLINT
    val mask = if (config.depthWrite) ColorTargetState.WRITE_ALL else ColorTargetState.WRITE_COLOR
    pipeline = legacyHaloPipeline(blend, mask)
}
