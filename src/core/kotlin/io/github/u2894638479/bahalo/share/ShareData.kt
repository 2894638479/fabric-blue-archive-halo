package io.github.u2894638479.bahalo.share

/** Wire values only. No editor defaults, Minecraft classes, JSON, or collector of private settings. */
internal enum class ShareKind(val header: String, val player: Boolean, val group: Boolean) {
    PLAYER_SINGLE("BAH1.PS.", true, false),
    PLAYER_GROUP("BAH1.PG.", true, true),
    BEACON_SINGLE("BAH1.BS.", false, false),
    BEACON_GROUP("BAH1.BG.", false, true);

    fun checkCount(count: Int) {
        require(count in 1..255 && (group || count == 1) && (!player || count <= 3))
    }
}

internal class ShareFailure(val key: String, vararg val args: Any) : IllegalArgumentException(key)

internal data class ShareData(val kind: ShareKind, val rings: List<SharedRing>)
internal data class DecodedShare(val data: ShareData, val skippedFields: Int)

internal data class SharedRing(
    val autoSide: Boolean,
    val sides: Int,
    val radius: Double,
    val width: Double,
    val height: Double,
    val cycle: Long,
    val style: SharedStyle,
    val sampler: SharedSampler,
    val children: List<SharedChild>
) {
    init {
        require(sides in 3..100 && radius.isFinite() && radius > 0.0)
        require(width.isFinite() && width >= 0.0 && height.isFinite())
        checkCycle(cycle)
    }
}

internal data class SharedChild(val orbit: Long, val ring: SharedRing) {
    init { checkCycle(orbit) }
}

private fun checkCycle(ticks: Long) {
    require(ticks != Long.MIN_VALUE && (ticks == 0L || ticks !in -79L..79L))
}

internal interface SharedStyle {
    data class Radar(val min: Double, val max: Double, val length: Double) : SharedStyle {
        init { require(min in 0.0..max && max <= 1.0 && length in 0.0..1.0) }
    }

    data class Pulse(val min: Double, val max: Double, val count: Int) : SharedStyle {
        init { require(min in 0.0..max && max <= 1.0 && count in 2..33) }
    }
}

internal interface SharedSampler {
    data class Fixed(val rgba: Int) : SharedSampler
    data class Sample(val height: Int) : SharedSampler
}

internal fun checkChildren(path: String, count: Int, depth: Int) {
    if (count > 2 - depth) throw ShareFailure("children", path, count, 2 - depth)
}
