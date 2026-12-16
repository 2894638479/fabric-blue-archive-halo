package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.network.AbstractClientPlayerEntity
import kotlin.math.PI

context(rp: RenderParam)
fun renderPlayerRing(entity: AbstractClientPlayerEntity) {
    if(!Config.instance.special.enablePlayerHalos) return
    val rings = Config.instance.roster.rings(entity.name.string)
    if (rings.isEmpty()) return
    val yaw = entity.yaw * PI / 180
    val pitch = entity.pitch * PI / 180
    // Requesting this layer again flushes the previous strip. Each strip has an
    // even vertex count and duplicate ends, so this player's rings can share it.
    val consumer = ringVertexConsumer()
    stack {
        ms.translate(0.0,1.5,0.0)
        rings.forEach {
            renderRingInfo(it, emptyList(), yaw, pitch, consumer)
        }
    }
}
