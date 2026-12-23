package io.github.u2894638479.bahalo.config

import kotlinx.serialization.Serializable
import kotlin.math.max

@Serializable
@JvmInline
value class BeaconLevelRings(
    val map: MutableMap<Int, MutableList<RingInfo>> = mutableMapOf(),
) : Map<Int, MutableList<RingInfo>> by map {

    fun limit(level: Int) = max(0, level + 3)

    private fun radiusRange(count: Int) = 10.0..(count * 50.0 + 100.0)

    fun ringConstraint(level: Int) = object : RingInfo.Constraint {
        override val radiusRange = radiusRange(limit(level))
        override val heightRange: ClosedFloatingPointRange<Double>
            get() = 0.0..radiusRange.endInclusive
        override val widthRange: ClosedFloatingPointRange<Double>
            get() = 0.5..5.0
        override val fixSampler: Boolean
            get() = false
        override val maxSubRingNum: Int
            get() = 2
    }

    fun check() = apply {
        map.keys.removeIf { it <= 0 }
        entries.forEach { (level,list) ->
            val max = limit(level)
            if(list.size > max) list.subList(max,list.size).clear()
        }
    }

    // Preserve the original generated beacon, even when more rings can be added.
    fun defaultRings(level: Int): MutableList<RingInfo> {
        val count = max(0, level + 1)
        return MutableList(count) { ring(it, count) }
    }

    fun newRing(level: Int) = ring(limit(level) - 1, limit(level))

    private fun ring(index: Int, count: Int) = RingInfo().apply {
        val range = radiusRange(count)
        radius = range.start + index * (range.endInclusive - range.start) / count
        height = range.endInclusive * 0.8
        sampler = ColorSampler.Sample().also { it.height = index + 1 }
    }

    override fun get(key: Int) = map[key] ?: defaultRings(key).also{
        map[key] = it
        Config.save()
    }

}
