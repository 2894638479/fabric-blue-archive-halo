package io.github.u2894638479.bahalo.math

import kotlinx.serialization.Serializable

@Serializable
@JvmInline
value class HaloColor(val rgbaInt: Int) {
    val argbInt: Int get() = rgbaInt.rotateRight(8)

    fun withAlphaFactor(factor: Double): HaloColor {
        val alpha = (((rgbaInt and 0xff) / 255.0 * factor * 255).toInt()).coerceIn(0, 255)
        return HaloColor((rgbaInt and -0x100) or alpha)
    }

    companion object {
        val WHITE = ofARGB(-1)
        fun ofARGB(argb: Int) = HaloColor(argb.rotateLeft(8))
    }
}
