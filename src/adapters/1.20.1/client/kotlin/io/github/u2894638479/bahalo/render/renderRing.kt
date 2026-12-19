package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.Entry
import io.github.u2894638479.bahalo.math.HaloColor
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.VertexConsumer

typealias RenderOutput = net.minecraft.client.render.VertexConsumerProvider

context(rp: RenderParam)
internal fun ringVertexConsumer(): VertexConsumer = vc.getBuffer(RenderLayer.getBeaconBeam(Entry.texture, true))

context(rp: RenderParam)
fun renderRing(
    radius: Double,
    width: Double,
    sides: Int,
    columnSides: Int,
    sharedConsumer: VertexConsumer? = null,
    colorBy0to1: (Double) -> HaloColor
) {
    val consumer = sharedConsumer ?: ringVertexConsumer()
    val modelMatrix = ms.peek().positionMatrix

    ringGeometry(
        radius = radius,
        width = width,
        sides = sides,
        columnSides = columnSides,
        colorAt = { colorBy0to1(it).argbInt },
        submit = { writeVertices ->
            writeVertices(RingVertexSink { x, y, z, argb ->
                consumer.vertex(modelMatrix, x, y, z).color(argb).next()
            })
        }
    )
}
