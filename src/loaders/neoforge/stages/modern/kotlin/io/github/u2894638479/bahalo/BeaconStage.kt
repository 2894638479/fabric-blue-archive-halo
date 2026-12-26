package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.neoforged.bus.api.IEventBus
import net.neoforged.neoforge.client.event.EntityRenderersEvent

internal fun registerBeaconStage(modBus: IEventBus) {
    // LevelRendererMixin submits the cache through the same queue as Fabric.
    modBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
        event.registerBlockEntityRenderer(haloBeaconType) { BeaconHaloRenderer() }
    }
}
