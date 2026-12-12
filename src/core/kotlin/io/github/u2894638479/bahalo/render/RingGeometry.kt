package io.github.u2894638479.bahalo.render

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** Portable ring tessellation; colorAt receives normalized angle and returns ARGB. */
fun interface RingVertexSink {
    fun vertex(x: Float, y: Float, z: Float, argb: Int)
}

fun ringGeometry(radius: Double, width: Double, sides: Int, columnSides: Int,
                 colorAt: (Double) -> Int, quads: Boolean = false,
                 submit: ((RingVertexSink) -> Unit) -> Unit) {
    if (sides < 3 || columnSides < 3) return
    val angles = Array(sides + 1) { i ->
        val angle = 2 * PI * i / sides
        AngleSample(cos(angle).toFloat(), sin(angle).toFloat(), colorAt(angle / (2 * PI)))
    }
    submit { sink ->
        val hScale = 1 / cos(PI / sides)
        fun vertex(sample: AngleSample, r: Float, y: Float) = sink.vertex(
            r * sample.cos, y, r * sample.sin, sample.argb)
        fun edge(r1: Float, r2: Float, y1: Float, y2: Float) {
            if (quads) {
                for (i in 0 until sides) {
                    val previous = angles[i]
                    val next = angles[i + 1]
                    vertex(previous, r1, y1)
                    vertex(previous, r2, y2)
                    vertex(next, r2, y2)
                    vertex(next, r1, y1)
                }
                return
            }
            vertex(angles.first(), r1, y1)
            vertex(angles.first(), r1, y1)
            for (sample in angles) {
                vertex(sample, r1, y1)
                vertex(sample, r2, y2)
            }
            vertex(angles.last(), r2, y2)
            vertex(angles.last(), r2, y2)
        }
        for (i in columnSides downTo 1) {
            val a = 2 * PI * i / columnSides
            val b = 2 * PI * (i - 1) / columnSides
            edge((radius + width * sin(a) * hScale).toFloat(), (radius + width * sin(b) * hScale).toFloat(),
                (width * cos(a)).toFloat(), (width * cos(b)).toFloat())
        }
    }
}

private data class AngleSample(val cos: Float, val sin: Float, val argb: Int)
