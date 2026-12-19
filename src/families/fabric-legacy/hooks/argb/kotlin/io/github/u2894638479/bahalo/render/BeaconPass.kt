package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.cache.BeaconCache
import io.github.u2894638479.bahalo.cache.BeaconCacheMap
import io.github.u2894638479.bahalo.cache.BeaconCacheMapMap
import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.config.ColorSampler
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.math.Vec3L
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.client.render.VertexConsumerProvider
import net.minecraft.client.util.math.MatrixStack

// true delegates the original beam to vanilla. Cached beams are drawn in the world pass.
internal fun renderBeaconHalo(
    entity: BeaconBlockEntity, tickDelta: Float, matrices: MatrixStack, vertexConsumers: VertexConsumerProvider
): Boolean {
    if (!Config.instance.special.enableBeaconHalos) return true
    val segments = entity.beamSegments.ifEmpty { return false }.map {
        ColorSampler.Segment(it.height, HaloColor.ofARGB(it.color))
    }
    if (Config.instance.special.clientCache) {
        val pos = Vec3L(entity.pos)
        val map = BeaconCacheMap.current ?: return false
        val beacon = BeaconCache(segments, entity.level)
        if (map[pos] != beacon) {
            map[pos] = beacon
            BeaconCacheMapMap.save()
        }
        return false
    }
    context(RenderParam(vertexConsumers, matrices, entity.world?.time ?: return false, tickDelta)) {
        stack {
            ms.translate(0.5, 0.0, 0.5)
            Config.instance.levels[entity.level].forEach { renderRingInfo(it, segments) }
        }
    }
    return true
}
