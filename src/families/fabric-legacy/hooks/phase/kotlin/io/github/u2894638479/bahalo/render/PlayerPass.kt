package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.RingInfo
import net.minecraft.client.render.VertexConsumer

typealias PlayerPass = VertexConsumer

// These versions already set the write mask on their own beam phase.
context(rp: RenderParam)
internal fun playerPass(rings: List<RingInfo>): PlayerPass = ringVertexConsumer()
