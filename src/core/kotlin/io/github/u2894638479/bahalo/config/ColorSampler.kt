package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.math.HaloColor
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
sealed interface ColorSampler {
    val textKey: String
    @Serializable
    data class Segment(val height: Int, val color: HaloColor)
    fun sample(segments: List<Segment>): HaloColor

    @Serializable
    @SerialName("sample")
    class Sample : ColorSampler {
        override val textKey get() = "bahalo.sampler.sample"
        var height = 1
        override fun sample(segments: List<Segment>): HaloColor {
            if (segments.isEmpty()) return HaloColor.WHITE
            var sum = 0
            segments.forEach {
                sum += it.height
                if (sum > height) return it.color
            }
            return segments.last().color
        }
    }

    @Serializable
    @SerialName("fixed")
    class Fixed : ColorSampler {
        override val textKey get() = "bahalo.sampler.fixed"
        var color = HaloColor.WHITE
        override fun sample(segments: List<Segment>) = color
    }
}
