package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.share.Bah1Codec
import io.github.u2894638479.bahalo.share.ShareFailure
import io.github.u2894638479.bahalo.share.ShareKind
import kotlinx.serialization.json.Json

/** One modal, one destination. Nothing from the clipboard is retained except a decoded preview. */
internal class RingShare(
    private val list: MutableList<RingInfo>,
    private val selected: RingInfo?,
    private val limit: Int,
    private val constraint: RingInfo.Constraint,
    private val current: () -> List<RingInfo>?
) {
    private companion object {
        const val PLAYER_REACH = 0.36
        const val PLAYER_BASE_HEIGHT = 0.70
    }

    val group = selected == null
    private val original = list.toList()
    val count = if (group) list.size else 1
    private val index = if (group) -1 else list.indexOfFirst { it === selected }

    class Message(val key: String, vararg val args: Any)
    class Change(val path: String, val field: String, val before: Double, val after: Double)
    class Preview(
        val rings: List<RingInfo>,
        val source: ShareKind,
        val skippedFields: Int,
        val scale: Double,
        private val targetSnapshot: String
    ) {
        val changes = mutableListOf<Change>()
        val fixedColors = mutableListOf<String>()

        // An editor can mutate a style or sub-ring without replacing any list entry.
        fun stillMatches(target: List<RingInfo>) = try {
            targetSnapshot == Json.encodeToString(target)
        } catch (_: IllegalArgumentException) {
            false // E.g. an unfinished numeric edit must also invalidate confirmation.
        }
    }

    var message: Message? = null
        private set
    var preview: Preview? = null
        private set

    private fun stillCurrent() = current() === list && list == original && (group || index >= 0)

    fun copy(write: (String) -> Unit) {
        preview = null
        if (!stillCurrent()) return report("stale")
        if (list.isEmpty()) return report("emptyGroup")
        val code = try {
            val rings = if (selected == null) list else listOf(selected)
            Bah1Codec.standard.encode(shareData(constraint.fixSampler, group, rings))
        } catch (failure: ShareFailure) {
            return report(failure.key, *failure.args)
        } catch (_: IllegalArgumentException) {
            return report("cannotCopy")
        }
        try {
            write(code)
            report("copied")
        } catch (_: Exception) {
            report("clipboard")
        }
    }

    private fun report(key: String, vararg args: Any) { message = Message(key, *args) }

    fun paste(read: () -> String) {
        preview = null // even a failed second paste must invalidate the old confirmation
        message = null
        if (!stillCurrent()) return report("stale")
        val code = try { read() } catch (_: Exception) { return report("clipboard") }
        try {
            val (data, skipped) = Bah1Codec.standard.decode(code)
            if (data.kind.group != group) return report(if (group) "useSingle" else "useGroup")
            if (data.rings.size > limit) return report("capacity", data.rings.size, limit)
            val fromPlayer = data.kind.player
            val rings = data.rings.map { it.toEditor() }
            val toHead = !fromPlayer && constraint.fixSampler
            val scale = if (toHead) PLAYER_REACH / rings.maxOf(::reach) else scaleFor(rings, fromPlayer)
            val mainHeights = if (toHead) translatedBeaconHeights(rings, scale) else null
            // This local snapshot guards confirmation. It never goes on the clipboard.
            val candidate = Preview(rings, data.kind, skipped, scale, Json.encodeToString(list))
            for ((i, ring) in rings.withIndex()) {
                if (!candidate.adapt(ring, constraint, (i + 1).toString(), scale, mainHeights?.get(i))) return
            }
            preview = candidate
        } catch (failure: ShareFailure) {
            report(failure.key, *failure.args)
        } catch (_: IllegalArgumentException) {
            report("invalid")
        }
    }

    fun confirm(): Boolean {
        val pending = preview ?: return false
        preview = null
        if (!stillCurrent() || !pending.stillMatches(list)) {
            report("stale")
            return false
        }
        if (group) {
            list.clear()
            list.addAll(pending.rings)
        } else {
            list[index] = pending.rings.single()
        }
        return true
    }

    // Player -> beacon still uses the ratio of the legal radius minima.
    private fun scaleFor(rings: List<RingInfo>, fromPlayer: Boolean): Double {
        val factor = if (fromPlayer && !constraint.fixSampler) 100.0 else 1.0
        val largest = rings.maxOf { it.radius }
        require((largest * factor).isFinite())
        return if (largest * factor > constraint.radiusRange.endInclusive)
            constraint.radiusRange.endInclusive / largest else factor
    }

    // Each child's centre orbits the parent at the parent's radius.
    private fun reach(ring: RingInfo): Double {
        require(ring.radius.isFinite() && ring.radius > 0.0)
        val child = ring.subRings.maxOfOrNull { reach(it.ringInfo) } ?: 0.0
        val result = ring.radius + child
        require(result.isFinite() && result > 0.0)
        return result
    }

    private fun translatedBeaconHeights(rings: List<RingInfo>, scale: Double): List<Double> {
        require(scale.isFinite() && scale > 0.0)
        val heights = rings.map { it.height * scale }
        require(heights.all { it.isFinite() })
        val low = heights.min()
        val span = heights.max() - low
        require(span.isFinite())
        val room = constraint.heightRange.endInclusive - PLAYER_BASE_HEIGHT
        val factor = if (span > room) room / span else 1.0
        return heights.map { PLAYER_BASE_HEIGHT + (it - low) * factor }
    }

    private fun Preview.adapt(ring: RingInfo, bounds: RingInfo.Constraint, path: String, scale: Double, mainHeight: Double? = null): Boolean {
        if (ring.subRings.size > bounds.maxSubRingNum) {
            message = Message("children", path, ring.subRings.size, bounds.maxSubRingNum)
            return false
        }
        fun adjust(name: String, old: Double, range: ClosedFloatingPointRange<Double>, target: Double): Double {
            require(old.isFinite() && target.isFinite())
            val value = target.coerceIn(range)
            if (old != value) changes += Change(path, name, old, value)
            return value
        }
        ring.radius = adjust("radius", ring.radius, bounds.radiusRange, ring.radius * scale)
        ring.width = adjust("width", ring.width, bounds.widthRange, ring.width * scale)
        ring.height = adjust("height", ring.height, bounds.heightRange, mainHeight ?: (ring.height * scale))
        if (bounds.fixSampler && ring.sampler is ColorSampler.Sample) {
            fixedColors += path
            ring.sampler = ColorSampler.Fixed()
        }
        for ((i, child) in ring.subRings.withIndex()) {
            val childPath = "$path.${i + 1}"
            if (!adapt(child.ringInfo, ring.subRingConstraint(bounds), childPath, scale)) return false
        }
        return true
    }
}
