package io.github.u2894638479.bahalo.config

import kotlinx.serialization.Serializable

@Serializable
@JvmInline
value class PlayerRings(
    val map: MutableMap<String, MutableList<RingInfo>> = mutableMapOf()
): Map<String, MutableList<RingInfo>> by map {

    fun ringNum(bonus: Boolean) = if(bonus) 3 else 2

    fun ringConstraint() = object : RingInfo.Constraint {
        override val radiusRange get() = 0.1..1.0
        override val heightRange get() = 0.3..1.0
        override val widthRange get() = 0.01..0.2
        override val fixSampler get() = true
        override val maxSubRingNum get() = 2
    }

    fun check(bonus: Boolean) = apply {
        values.forEach { list ->
            val max = ringNum(bonus)
            if(list.size > max) list.subList(max,list.size).clear()
        }
    }

    fun defaultRings(bonus: Boolean) = MutableList(ringNum(bonus)) { index ->
        val range = ringConstraint().radiusRange
        val radius = range.start + index * (range.endInclusive - range.start) / ringNum(bonus)
        RingInfo().also {
            it.radius = radius
            it.height = 0.68 + 0.02*index
            it.width = 0.05
        }
    }

    override fun get(key: String) = map[key] ?: defaultRings(false).also{
        map[key] = it
        Config.save()
    }

}
