package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.math.HaloColor
import net.minecraft.client.render.VertexConsumer

context(rp: RenderParam)
fun renderRing(
    radius: Double,
    width: Double,
    sides: Int,
    columnSides: Int,
    sharedConsumer: VertexConsumer? = null,
    colorBy0to1: (Double) -> HaloColor
) {
    ringGeometry(
        radius = radius,
        width = width,
        sides = sides,
        columnSides = columnSides,
        colorAt = { colorBy0to1(it).argbInt },
        submit = { writeVertices ->
            submitRing(sharedConsumer) { entry, consumer ->
                // The original stack can already be popped at dispatch time.
                val matrix = entry.positionMatrix
                writeVertices(RingVertexSink { x, y, z, argb ->
                    consumer.vertex(matrix, x, y, z).color(argb)
                })
            }
        }
    )
}
