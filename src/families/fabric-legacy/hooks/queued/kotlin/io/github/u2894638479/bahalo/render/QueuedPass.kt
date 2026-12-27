package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.RingInfo
import io.github.u2894638479.bahalo.playerRingLayer
import io.github.u2894638479.bahalo.ringLayer
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.VertexConsumer
import net.minecraft.client.render.command.OrderedRenderCommandQueue
import net.minecraft.client.util.math.MatrixStack

typealias RenderOutput = OrderedRenderCommandQueue

// The queue supplies the consumer at dispatch time.
typealias PlayerPass = RenderLayer

internal fun playerPass(rings: List<RingInfo>): PlayerPass = playerRingLayer(rings)

context(rp: RenderParam)
internal inline fun submitRing(shared: PlayerPass?, crossinline draw: (MatrixStack.Entry, VertexConsumer) -> Unit) {
    vc.submitCustom(ms, shared ?: ringLayer()) { entry, consumer -> draw(entry, consumer) }
}
