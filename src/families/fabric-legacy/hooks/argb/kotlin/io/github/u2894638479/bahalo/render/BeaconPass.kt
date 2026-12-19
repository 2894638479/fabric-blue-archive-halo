package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.cache.BeaconCache
import io.github.u2894638479.bahalo.cache.BeaconCacheMap
import io.github.u2894638479.bahalo.cache.BeaconCacheMapMap
import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.config.ColorSampler
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.math.Vec3L
import net.minecraft.block.entity.BeaconBlockEntity

// Capture while the entity is available. Only one of the world and direct passes
// may submit the same beam.
internal fun collectDirectBeacon(entity: BeaconBlockEntity): BeaconCache? {
    val segments = entity.beamSegments.ifEmpty { return null }.map {
        ColorSampler.Segment(it.height, HaloColor.ofARGB(it.color))
    }
    val beacon = BeaconCache(segments, entity.level)
    if (!Config.instance.special.clientCache) return beacon
    val pos = Vec3L(entity.pos)
    val map = BeaconCacheMap.current ?: return null
    if (map[pos] != beacon) {
        map[pos] = beacon
        BeaconCacheMapMap.save()
    }
    return null
}

context(rp: RenderParam)
internal fun renderDirectBeacon(beacon: BeaconCache) {
    stack {
        ms.translate(0.5, 0.0, 0.5)
        Config.instance.levels[beacon.level].forEach { renderRingInfo(it, beacon.segments) }
    }
}
