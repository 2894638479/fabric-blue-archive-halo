package io.github.u2894638479.bahalo.config

import kotlinx.serialization.EncodeDefault
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.Serializable
import kotlin.random.Random

@Serializable
class RingInfo {
    var radius = 100.0
    // A random default cannot be reconstructed if the serializer omits it.
    @OptIn(ExperimentalSerializationApi::class)
    @EncodeDefault
    var cycle = 300L + Random.nextInt(0,100)
    var width = 2.0
    var style: RingStyle = RingStyle.Radar()
    var height = 0.0
    var sampler: ColorSampler = ColorSampler.Fixed()
    var sides = 3
    var autoSide = true

    var speed get() = if(cycle == 0L) 0.0 else 400.0/cycle
        set(value) { cycle = if(value == 0.0) 0L else (400.0/value).toLong() }

    val subRings = mutableListOf<SubRingInfo>()

    interface Constraint {
        val radiusRange: ClosedFloatingPointRange<Double>
        val heightRange: ClosedFloatingPointRange<Double>
        val widthRange: ClosedFloatingPointRange<Double>
        val fixSampler: Boolean
        val maxSubRingNum: Int
        companion object {
            operator fun Constraint.contains(ring: RingInfo):Boolean = ring.height in heightRange
                    && ring.radius in radiusRange
                    && ring.width in widthRange
                    && ring.subRings.size <= maxSubRingNum
                    && (ring.sampler is ColorSampler.Fixed || !fixSampler)
                    && ring.subRings.all { it.ringInfo in ring.subRingConstraint(this) }
        }
    }

    fun subRingConstraint(constraint: Constraint) = object: Constraint by constraint {
        override val radiusRange get() = radius/100..radius/4
        override val widthRange get() = 0.0..width
        override val heightRange get() = -radius/8..radius/8
        override val maxSubRingNum get() = constraint.maxSubRingNum - 1
    }
}

// The whole player, including nested rings, shares a draw pass. A single fade
// or unknown sample means we must preserve blending for that pass.
internal fun List<RingInfo>.isOpaquePlayerGroup(): Boolean = isNotEmpty() && all { it.isOpaque() }

private fun RingInfo.isOpaque(): Boolean {
    val fixed = sampler as? ColorSampler.Fixed ?: return false
    if ((fixed.color.rgbaInt and 0xff) != 255) return false
    val solid = when (val effect = style) {
        is RingStyle.Radar -> effect.minAlpha == 1.0 && effect.maxAlpha == 1.0
        is RingStyle.Pulse -> effect.minAlpha == 1.0 && effect.maxAlpha == 1.0
    }
    return solid && subRings.all { it.ringInfo.isOpaque() }
}
