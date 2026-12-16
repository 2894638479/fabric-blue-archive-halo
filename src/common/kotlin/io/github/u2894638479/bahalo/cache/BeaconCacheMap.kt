package io.github.u2894638479.bahalo.cache

import io.github.u2894638479.bahalo.math.Vec3L
import kotlinx.serialization.Serializable

internal typealias CachedBeacon = Map.Entry<Vec3L, BeaconCache>

@Serializable
@JvmInline
value class BeaconCacheMap(
    val map: MutableMap<Vec3L, BeaconCache> = mutableMapOf()
): MutableMap<Vec3L, BeaconCache> by map {
    /** Don't treat a partially loaded beacon base as a destroyed beacon. */
    internal fun removeInactive(
        chunkLoaded: (Int, Int) -> Boolean,
        active: (Vec3L) -> Boolean
    ): Boolean = keys.removeIf { pos ->
        val cx = pos.x.toInt() shr 4
        val cz = pos.z.toInt() shr 4
        val loaded = (cx - 1..cx + 1).all { x ->
            (cz - 1..cz + 1).all { z -> chunkLoaded(x, z) }
        }
        loaded && !active(pos)
    }

    /** A newly encountered beacon may bridge more than one existing group. */
    internal fun groups(radius: Double): List<List<CachedBeacon>> {
        val groups = mutableListOf<MutableList<CachedBeacon>>()
        for (entry in entries) {
            val matches = groups.filter { group ->
                group.any { other ->
                    entry.key.y == other.key.y && entry.value.segments == other.value.segments &&
                        entry.key.distanceTo(other.key) <= radius + 0.001
                }
            }
            val first = matches.firstOrNull()
            if (first == null) {
                groups.add(mutableListOf(entry))
            } else {
                first.add(entry)
                for (other in matches.drop(1)) {
                    first.addAll(other)
                    groups.remove(other)
                }
            }
        }
        return groups
    }

    companion object {
        operator fun get(key: WorldKey) = BeaconCacheMapMap.instance[key]
        val current get() = WorldKey.current?.let { get(it) }
    }
}
