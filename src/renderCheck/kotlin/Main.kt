import io.github.u2894638479.bahalo.render.RingVertexSink
import io.github.u2894638479.bahalo.render.ringGeometry
import io.github.u2894638479.bahalo.render.rotation
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.sqrt

private data class V(val x: Float, val y: Float, val z: Float, val color: Int)

fun main() {
    val samples = mutableListOf<Double>()
    val committed = mutableListOf<(RingVertexSink) -> Unit>()
    ringGeometry(2.0, .5, 4, 4, {
        samples.add(it)
        samples.size
    }) { committed.add(it) }
    check(samples == listOf(0.0, .25, .5, .75, 1.0) && committed.size == 1)
    val vertices = mutableListOf<V>()
    committed.single().invoke { x, y, z, color -> vertices.add(V(x, y, z, color)) }
    check(samples.size == 5 && vertices.size == 4 * 14)
    for (strip in vertices.chunked(14)) {
        check(strip.take(3).all { it == strip.first() })
        check(strip.takeLast(3).all { it == strip.last() })
        check(strip.map { it.color } == listOf(1, 1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 5, 5))
    }
    // First strip goes from the top to the inside; the quarter turn points along +Z.
    check(vertices.first() == V(2f, .5f, 0f, 1))
    check(vertices[3].x == (2 - .5 * sqrt(2.0)).toFloat() && abs(vertices[3].y) < 1e-6f)
    check(abs(vertices[4].x) < 1e-6f && vertices[4].z == 2f)
    check(vertices[17].y == -.5f)

    for (sides in listOf(3, 5, 8)) {
        var count = 0
        ringGeometry(1.25, .2, sides, 5, { count++; 0xff00ff00.toInt() }) { write ->
            var emitted = 0
            write { _, _, _, _ -> emitted++ }
            check(emitted == 5 * (2 * sides + 6))
        }
        check(count == sides + 1)
    }
    for (badSides in listOf(0, 1, 2)) {
        var called = false
        ringGeometry(1.0, 1.0, badSides, 4, { error("sampled invalid ring") }) { called = true }
        check(!called)
    }
    var invalidColumns = false
    ringGeometry(1.0, 1.0, 4, 2, { error("sampled invalid ring") }) { invalidColumns = true }
    check(!invalidColumns)

    // Multiple rings of one player share a TRIANGLE_STRIP. Joining them must not
    // produce a bridge triangle or reverse the winding of the following ring.
    fun triangles(strip: List<V>) = strip.windowed(3).mapIndexedNotNull { i, (a, b, c) ->
        when {
            a == b || b == c || a == c -> null
            i % 2 == 0 -> listOf(a, b, c)
            else -> listOf(b, a, c)
        }
    }
    val rings = listOf(3, 4, 17, 32).mapIndexed { index, sides ->
        val ring = mutableListOf<V>()
        ringGeometry(0.5, 0.02, sides, 3 + index, { index }) { write ->
            write { x, y, z, color -> ring.add(V(x + 3 * index, y, z, color)) }
        }
        ring
    }
    check(triangles(rings.flatten()) == rings.flatMap(::triangles))

    // Each independent quad follows the corresponding strip cell's winding: i1, i2, j2, j1.
    for (sides in listOf(3, 4, 7)) {
        val sampled = mutableListOf<Double>()
        val stripJobs = mutableListOf<(RingVertexSink) -> Unit>()
        val quadJobs = mutableListOf<(RingVertexSink) -> Unit>()
        ringGeometry(1.7, .35, sides, 3, { sampled.add(it); (it * 10000).toInt() }) {
            stripJobs.add(it)
        }
        check(sampled.size == sides + 1 && sampled.indices.all { abs(sampled[it] - it.toDouble() / sides) < 1e-12 })
        ringGeometry(1.7, .35, sides, 3, { sampled.add(it); (it * 10000).toInt() }, quads = true) {
            quadJobs.add(it)
        }
        check(sampled.size == 2 * (sides + 1) && quadJobs.size == 1)
        val stripVertices = mutableListOf<V>()
        stripJobs.single().invoke { x, y, z, color -> stripVertices.add(V(x, y, z, color)) }
        val quadVertices = mutableListOf<V>()
        quadJobs.single().invoke { x, y, z, color -> quadVertices.add(V(x, y, z, color)) }
        check(sampled.size == 2 * (sides + 1)) // invoking either deferred job never resamples
        check(quadVertices.size == 3 * sides * 4)
        for (edge in 0 until 3) for (i in 0 until sides) {
            val strip = stripVertices.subList(edge * (2 * sides + 6), (edge + 1) * (2 * sides + 6))
            val base = 2 + 2 * i
            val expected = listOf(strip[base], strip[base + 1], strip[base + 3], strip[base + 2])
            val face = quadVertices.subList((edge * sides + i) * 4, (edge * sides + i + 1) * 4)
            check(face == expected) { "quad order mismatch for sides=$sides edge=$edge interval=$i" }
        }
    }
    for (badSides in listOf(0, 2)) {
        var called = false
        ringGeometry(1.0, 1.0, badSides, 4, { error("sampled invalid ring") }, quads = true) { called = true }
        check(!called)
    }
    var invalidQuadColumns = false
    ringGeometry(1.0, 1.0, 4, 2, { error("sampled invalid ring") }, quads = true) {
        invalidQuadColumns = true
    }
    check(!invalidQuadColumns)

    check(rotation(0, 0.0, 20) == 0.0)
    check(rotation(5, 0.0, 20) == PI / 2)
    check(rotation(5, 0.0, -20) == -PI / 2)
    check(rotation(24, .5, 20) == rotation(4, .5, 20))
    check(rotation(3, .5, 0) == 0.0)
}
