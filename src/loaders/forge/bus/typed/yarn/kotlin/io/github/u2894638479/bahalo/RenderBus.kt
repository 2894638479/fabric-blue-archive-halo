package io.github.u2894638479.bahalo

import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

internal fun onRegisterRenderers(context: FMLJavaModLoadingContext,
                                 register: (EntityRenderersEvent.RegisterRenderers) -> Unit) {
    EntityRenderersEvent.RegisterRenderers.getBus(context.modBusGroup).addListener { event ->
        register(event)
    }
}
