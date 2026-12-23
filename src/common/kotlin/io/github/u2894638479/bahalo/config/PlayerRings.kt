package io.github.u2894638479.bahalo.config

import kotlinx.serialization.Serializable

@Serializable
@JvmInline
value class PlayerRings(
    val map: MutableMap<String, MutableList<RingInfo>> = mutableMapOf()
): Map<String, MutableList<RingInfo>> by map {

    val limit get() = 3

    fun ringConstraint() = object : RingInfo.Constraint {
        override val radiusRange get() = 0.1..1.0
        override val heightRange get() = 0.3..1.0
        override val widthRange get() = 0.01..0.2
        override val fixSampler get() = true
        override val maxSubRingNum get() = 2
    }

    fun check() = apply {
        values.forEach { list ->
            if (list.size > limit) list.subList(limit, list.size).clear()
        }
    }

    // Initial appearance is independent of the editor's capacity.
    fun defaultRings() = MutableList(2) { ring(it, 2) }

    fun newRing() = ring(limit - 1, limit)

    private fun ring(index: Int, count: Int) = RingInfo().apply {
        val range = ringConstraint().radiusRange
        radius = range.start + index * (range.endInclusive - range.start) / count
        height = 0.68 + 0.02 * index
        width = 0.05
    }
}
