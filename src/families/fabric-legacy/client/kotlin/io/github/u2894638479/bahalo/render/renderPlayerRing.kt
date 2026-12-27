package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.config.Config
import kotlin.math.PI

context(rp: RenderParam)
fun renderPlayerRing(name: String, yawDegrees: Float, pitchDegrees: Float) {
    if(!Config.instance.special.enablePlayerHalos) return
    val rings = Config.instance.roster.rings(name)
    if (rings.isEmpty()) return
    val yaw = yawDegrees * PI / 180
    val pitch = pitchDegrees * PI / 180
    // Select once per player. Queues retain the layer, buffered renderers the consumer.
    val pass = playerPass(rings)
    stack {
        ms.translate(0.0,1.5,0.0)
        rings.forEach {
            renderRingInfo(it, emptyList(), yaw, pitch, pass)
        }
    }
}
