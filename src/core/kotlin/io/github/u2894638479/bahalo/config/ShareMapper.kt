package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.share.*

/** Only this boundary knows both the on-disk editor models and the share protocol. */
internal fun shareData(player: Boolean, group: Boolean, rings: List<RingInfo>): ShareData {
    val kind = ShareKind.entries.single { it.player == player && it.group == group }
    kind.checkCount(rings.size)
    return ShareData(kind, rings.mapIndexed { i, ring -> ring.toShare(0, (i + 1).toString()) })
}

private fun RingInfo.toShare(depth: Int, path: String): SharedRing {
    checkChildren(path, subRings.size, depth)
    val effect = when (val value = style) {
        is RingStyle.Radar -> SharedStyle.Radar(value.minAlpha, value.maxAlpha, value.length)
        is RingStyle.Pulse -> SharedStyle.Pulse(value.minAlpha, value.maxAlpha, value.count)
    }
    val color = when (val value = sampler) {
        is ColorSampler.Fixed -> SharedSampler.Fixed(value.color.rgbaInt)
        is ColorSampler.Sample -> SharedSampler.Sample(value.height)
    }
    val children = subRings.mapIndexed { i, child ->
        SharedChild(child.cycle, child.ringInfo.toShare(depth + 1, "$path.${i + 1}"))
    }
    return SharedRing(autoSide, sides, radius, width, height, cycle, effect, color, children)
}

internal fun SharedRing.toEditor(target: RingInfo = RingInfo()): RingInfo {
    target.autoSide = autoSide
    target.sides = sides
    target.radius = radius
    target.width = width
    target.height = height
    target.cycle = cycle
    target.style = when (val value = style) {
        is SharedStyle.Radar -> RingStyle.Radar().apply {
            minAlpha = value.min
            maxAlpha = value.max
            length = value.length
        }
        is SharedStyle.Pulse -> RingStyle.Pulse().apply {
            minAlpha = value.min
            maxAlpha = value.max
            count = value.count
        }
        else -> throw ShareFailure("unsupported")
    }
    target.sampler = when (val value = sampler) {
        is SharedSampler.Fixed -> ColorSampler.Fixed().apply { color = HaloColor(value.rgba) }
        is SharedSampler.Sample -> ColorSampler.Sample().apply { height = value.height }
        else -> throw ShareFailure("unsupported")
    }
    for (child in children) {
        target.subRings += SubRingInfo().apply {
            cycle = child.orbit
            child.ring.toEditor(ringInfo)
        }
    }
    return target
}
