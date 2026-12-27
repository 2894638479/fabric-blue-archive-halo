package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.RingInfo
import io.github.u2894638479.bahalo.playerRingLayer
import net.minecraft.client.render.VertexConsumer

typealias PlayerPass = VertexConsumer

context(rp: RenderParam)
internal fun playerPass(rings: List<RingInfo>): PlayerPass = vc.getBuffer(playerRingLayer(rings))
