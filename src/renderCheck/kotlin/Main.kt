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

    check(rotation(0, 0.0, 20) == 0.0)
    check(rotation(5, 0.0, 20) == PI / 2)
    check(rotation(5, 0.0, -20) == -PI / 2)
    check(rotation(24, .5, 20) == rotation(4, .5, 20))
    check(rotation(3, .5, 0) == 0.0)
}
