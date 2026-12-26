package io.github.u2894638479.bahalo.cache

import net.minecraft.client.Minecraft
import net.minecraft.world.level.block.entity.BeaconBlockEntity
import net.minecraft.world.level.chunk.status.ChunkStatus

private var ticks = 0L

internal fun maintainBeaconCache(client: Minecraft) {
    if (ticks++ % 20L != 0L) return
    val world = client.level ?: return
    val cache = BeaconCacheMap.current ?: return
    val changed = cache.removeInactive(
        chunkLoaded = { x, z -> world.chunkSource.getChunk(x, z, ChunkStatus.FULL, false) != null }
    ) { key ->
        val pos = key.toBlockPos()
        val beacon = world.getBlockEntity(pos) as? BeaconBlockEntity ?: return@removeInactive false
        if (beacon.levels == 0) {
            beacon.levels = BeaconBlockEntity.updateBase(world, pos.x, pos.y, pos.z)
        }
        // Obstructing the beam can leave the base level unchanged.
        beacon.levels > 0 && beacon.beamSections.isNotEmpty()
    }
    if (changed) BeaconCacheMapMap.save()
}
