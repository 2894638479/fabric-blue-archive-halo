package io.github.u2894638479.bahalo.cache

import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.world.chunk.ChunkStatus

internal fun registerBeaconCacheMaintenance() {
    var ticks = 0L
    ClientTickEvents.END_CLIENT_TICK.register { client ->
        if (ticks++ % 20L != 0L) return@register
        val world = client.world ?: return@register
        val cache = BeaconCacheMap.current ?: return@register
        val changed = cache.removeInactive(
            chunkLoaded = { x, z -> world.chunkManager.getChunk(x, z, ChunkStatus.FULL, false) != null }
        ) { key ->
            val pos = key.toBlockPos()
            val beacon = world.getBlockEntity(pos) as? BeaconBlockEntity ?: return@removeInactive false
            if (beacon.level == 0) {
                beacon.level = BeaconBlockEntity.updateLevel(world, pos.x, pos.y, pos.z)
            }
            // Obstructing the beam can leave the base level unchanged.
            beacon.level > 0 && beacon.beamSegments.isNotEmpty()
        }
        if (changed) BeaconCacheMapMap.save()
    }
}
