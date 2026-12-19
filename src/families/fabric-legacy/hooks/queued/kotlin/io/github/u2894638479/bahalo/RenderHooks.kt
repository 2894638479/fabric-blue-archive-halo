package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.fabricmc.fabric.impl.client.rendering.BlockEntityRendererRegistryImpl
import net.minecraft.block.entity.BlockEntityType

const val BLOCK_ENTITY_PASS = "fillBlockEntityRenderStates"

internal fun registerBeaconRenderers() {
    // QueuedWorldMixin submits the cache alongside the vanilla block entities.
    BlockEntityRendererRegistryImpl.register(BlockEntityType.BEACON) { BeaconHaloRenderer() }
}
