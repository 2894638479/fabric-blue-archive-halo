package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.useBeaconQuads

context(rp: RenderParam)
fun renderRing(
    radius: Double,
    width: Double,
    sides: Int,
    columnSides: Int,
    sharedPass: PlayerPass? = null,
    colorBy0to1: (Double) -> HaloColor
) {
    ringGeometry(
        radius = radius,
        width = width,
        sides = sides,
        columnSides = columnSides,
        colorAt = { colorBy0to1(it).argbInt },
        quads = useBeaconQuads,
        submit = { writeVertices ->
            submitRing(sharedPass) { entry, consumer ->
                // The original stack can already be popped at dispatch time.
                val matrix = entry.positionMatrix
                writeVertices(RingVertexSink { x, y, z, argb ->
                    val vertex = consumer.vertex(matrix, x, y, z).color(argb)
                    if (useBeaconQuads) {
                        vertex.texture(0.5f, 0.5f).light(0xF000F0).normal(entry, 0f, 1f, 0f)
                    }
                })
            }
        }
    )
}
