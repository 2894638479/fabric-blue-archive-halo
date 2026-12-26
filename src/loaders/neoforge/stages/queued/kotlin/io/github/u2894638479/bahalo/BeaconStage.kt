package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.neoforged.neoforge.client.event.EntityRenderersEvent
import net.neoforged.bus.api.IEventBus

internal fun registerBeaconStage(modBus: IEventBus) {
    // QueuedWorldMixin submits cached beacons; no second pass on the event bus.
    modBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON) { BeaconHaloRenderer() }
    }
}
