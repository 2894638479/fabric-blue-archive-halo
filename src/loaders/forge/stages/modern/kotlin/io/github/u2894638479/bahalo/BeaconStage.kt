package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

internal fun registerBeaconStage(@Suppress("UNUSED_PARAMETER") context: FMLJavaModLoadingContext) {
    // LevelRendererMixin, not an event listener, submits cached beacons.
    EntityRenderersEvent.RegisterRenderers.BUS.addListener { event ->
        event.registerBlockEntityRenderer(haloBeaconType) { BeaconHaloRenderer() }
    }
}
