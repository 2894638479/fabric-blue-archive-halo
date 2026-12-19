package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.ringLayer
import net.minecraft.client.render.VertexConsumer
import net.minecraft.client.render.command.OrderedRenderCommandQueue
import net.minecraft.client.util.math.MatrixStack

typealias RenderOutput = OrderedRenderCommandQueue

// The queue supplies the consumer at dispatch time.
context(rp: RenderParam)
internal fun ringVertexConsumer(): VertexConsumer? = null

context(rp: RenderParam)
internal inline fun submitRing(shared: VertexConsumer?, crossinline draw: (MatrixStack.Entry, VertexConsumer) -> Unit) {
    check(shared == null)
    vc.submitCustom(ms, ringLayer()) { entry, consumer -> draw(entry, consumer) }
}
