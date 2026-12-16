package io.github.u2894638479.bahalo.config

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject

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
    class Preview(val rings: List<RingInfo>, private val targetSnapshot: String) {
        val changes = mutableListOf<Change>()
        val fixedColors = mutableListOf<String>()

        // An editor can mutate a style or sub-ring without replacing any list entry.
        fun stillMatches(target: List<RingInfo>) = targetSnapshot == Json.encodeToString(target)
    }

    var message: Message? = null
        private set
    var preview: Preview? = null
        private set

    // The legacy single-ring payload is also understood by earlier releases. Group codes
    // carry no map keys (player names, beacon levels), global settings, or world data.
    @Serializable
    private class Group(val version: Int, val player: Boolean, val rings: List<RingInfo>)

    private fun stillCurrent() = current() === list && list == original && (group || index >= 0)

    fun copy(write: (String) -> Unit) {
        preview = null
        if (!stillCurrent()) return report("stale")
        if (list.isEmpty()) return report("emptyGroup")
        val code = try {
            val json = if (selected != null) Json.encodeToString(selected)
            else Json.encodeToString(Group(1, constraint.fixSampler, list))
            ShareCompression.encode(json)
        } catch (_: ShareCompression.TooLarge) {
            return report("large")
        } catch (_: IllegalArgumentException) {
            return report("invalid")
        }
        try {
            write(code)
            report("copied")
        } catch (_: Exception) {
            report("clipboard")
        }
    }

    private fun report(key: String) { message = Message(key) }

    fun paste(read: () -> String) {
        preview = null // even a failed second paste must invalidate the old confirmation
        message = null
        if (!stillCurrent()) return report("stale")
        val code = try { read() } catch (_: Exception) { return report("clipboard") }
        try {
            val json = ShareCompression.decode(code)
            // Only fixed field/type names occur as strings in this numeric format.
            // Reject escapes and bound nesting before recursively parsing untrusted JSON.
            var depth = 0
            var inString = false
            for (c in json) when (c) {
                '\\' -> throw IllegalArgumentException()
                '"' -> inString = !inString
                '{', '[' -> if (!inString) require(++depth <= 16)
                '}', ']' -> if (!inString) require(--depth >= 0)
            }
            val root = Json.parseToJsonElement(json).jsonObject
            require(root.isNotEmpty())
            val isGroup = "rings" in root
            if (isGroup != group) return report(if (isGroup) "useGroup" else "useSingle")
            val rings: List<RingInfo>
            val fromPlayer: Boolean
            if (group) {
                val array = root.getValue("rings").jsonArray
                if (array.size > limit) {
                    message = Message("capacity", array.size, limit)
                    return
                }
                require(array.isNotEmpty() && array.all { it.jsonObject.isNotEmpty() })
                val payload = Json.decodeFromJsonElement<Group>(root)
                if (payload.version != 1) return report("version")
                rings = payload.rings
                fromPlayer = payload.player
            } else {
                val ring = Json.decodeFromJsonElement<RingInfo>(root)
                rings = listOf(ring)
                // Legacy codes have no type tag. The two legal radius ranges do not overlap.
                fromPlayer = ring.radius <= 1.0
            }
            val candidate = Preview(rings, Json.encodeToString(list))
            val toHead = !fromPlayer && constraint.fixSampler
            val scale = if (toHead) PLAYER_REACH / rings.maxOf(::reach) else scaleFor(rings, fromPlayer)
            val mainHeights = if (toHead) translatedBeaconHeights(rings, scale) else null
            for ((i, ring) in rings.withIndex()) {
                if (!candidate.adapt(ring, constraint, (i + 1).toString(), scale, mainHeights?.get(i))) return
            }
            preview = candidate
        } catch (_: ShareCompression.TooLarge) {
            report("large")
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
        val room = constraint.heightRange.endInclusive - PLAYER_BASE_HEIGHT
        val factor = if (span > room) room / span else 1.0
        return heights.map { PLAYER_BASE_HEIGHT + (it - low) * factor }
    }

    private fun Preview.adapt(ring: RingInfo, bounds: RingInfo.Constraint, path: String, scale: Double, mainHeight: Double? = null): Boolean {
        if (ring.subRings.size > bounds.maxSubRingNum) {
            message = Message("children", path, ring.subRings.size, bounds.maxSubRingNum)
            return false
        }
        fun adjust(name: String, old: Double, range: ClosedFloatingPointRange<Double>, target: Double = old): Double {
            require(old.isFinite() && target.isFinite())
            val value = target.coerceIn(range)
            if (old != value) changes += Change(path, name, old, value)
            return value
        }
        ring.radius = adjust("radius", ring.radius, bounds.radiusRange, ring.radius * scale)
        ring.width = adjust("width", ring.width, bounds.widthRange, ring.width * scale)
        ring.height = adjust("height", ring.height, bounds.heightRange, mainHeight ?: (ring.height * scale))
        ring.sides = adjust("sides", ring.sides.toDouble(), 3.0..100.0).toInt()
        if (ring.speed !in -5.0..5.0) ring.speed = adjust("speed", ring.speed, -5.0..5.0)
        when (val style = ring.style) {
            is RingStyle.Radar -> {
                style.maxAlpha = adjust("maxAlpha", style.maxAlpha, 0.0..1.0)
                style.minAlpha = adjust("minAlpha", style.minAlpha, 0.0..style.maxAlpha)
                style.length = adjust("length", style.length, 0.0..1.0)
            }
            is RingStyle.Pulse -> {
                style.maxAlpha = adjust("maxAlpha", style.maxAlpha, 0.0..1.0)
                style.minAlpha = adjust("minAlpha", style.minAlpha, 0.0..style.maxAlpha)
                style.count = adjust("count", style.count.toDouble(), 2.0..33.0).toInt()
            }
        }
        if (bounds.fixSampler && ring.sampler is ColorSampler.Sample) {
            fixedColors += path
            ring.sampler = ColorSampler.Fixed()
        }
        for ((i, child) in ring.subRings.withIndex()) {
            val childPath = "$path.${i + 1}"
            if (child.revolutionSpeed !in -5.0..5.0) {
                val speed = child.revolutionSpeed
                child.revolutionSpeed = speed.coerceIn(-5.0, 5.0)
                changes += Change(childPath, "revolutionSpeed", speed, child.revolutionSpeed)
            }
            if (!adapt(child.ringInfo, ring.subRingConstraint(bounds), childPath, scale)) return false
        }
        return true
    }
}
