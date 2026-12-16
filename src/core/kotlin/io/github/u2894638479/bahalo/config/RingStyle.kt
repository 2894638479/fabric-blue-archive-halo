package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.math.HaloColor
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlin.math.max

@Serializable
sealed interface RingStyle {
    val textKey: String
    val next get() = when (this) {
        is Radar -> Pulse()
        is Pulse -> Radar()
    }
    fun color(direction: Double, color: HaloColor): HaloColor

    @Serializable
    @SerialName("radar")
    class Radar : RingStyle {
        override val textKey get() = "bahalo.style.radar"
        var minAlpha = 0.3
        var maxAlpha = 1.0
        var length = 0.25
        override fun color(direction: Double, color: HaloColor): HaloColor {
            if (length <= 0.0) return color.withAlphaFactor(minAlpha)
            val alphaRange = maxAlpha - minAlpha
            val radarAlpha = maxAlpha - alphaRange * direction / length
            return color.withAlphaFactor(max(minAlpha, radarAlpha))
        }
    }

    @Serializable
    @SerialName("pulse")
    class Pulse : RingStyle {
        override val textKey get() = "bahalo.style.pulse"
        var minAlpha = 0.1
        var maxAlpha = 0.8
        var count = 8
        override fun color(direction: Double, color: HaloColor): HaloColor {
            val highlight = ((direction * count * 2).toInt() % 2) != 0
            return color.withAlphaFactor(if (highlight) maxAlpha else minAlpha)
        }
    }
}
