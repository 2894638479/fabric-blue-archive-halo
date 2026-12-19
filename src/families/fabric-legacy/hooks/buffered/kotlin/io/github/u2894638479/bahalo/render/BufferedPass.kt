package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.ringLayer
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.client.render.VertexConsumer
import net.minecraft.client.render.VertexConsumerProvider
import net.minecraft.client.util.math.MatrixStack

typealias RenderOutput = VertexConsumerProvider

internal fun renderBeaconHalo(
    entity: BeaconBlockEntity, tickDelta: Float, matrices: MatrixStack, consumers: RenderOutput
): Boolean {
    if (!Config.instance.special.enableBeaconHalos) return true
    val beacon = collectDirectBeacon(entity) ?: return false
    context(RenderParam(consumers, matrices, entity.world?.time ?: return false, tickDelta)) {
        renderDirectBeacon(beacon)
    }
    return true
}

context(rp: RenderParam)
internal fun ringVertexConsumer(): VertexConsumer = vc.getBuffer(ringLayer())

context(rp: RenderParam)
internal inline fun submitRing(shared: VertexConsumer?, draw: (MatrixStack.Entry, VertexConsumer) -> Unit) {
    draw(ms.peek(), shared ?: ringVertexConsumer())
}
