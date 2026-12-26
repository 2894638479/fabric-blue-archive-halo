package io.github.u2894638479.bahalo.cache

import net.minecraft.client.MinecraftClient
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.world.chunk.ChunkStatus

private var ticks = 0L

internal fun maintainBeaconCache(client: MinecraftClient) {
    if (ticks++ % 20L != 0L) return
    val world = client.world ?: return
    val cache = BeaconCacheMap.current ?: return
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
