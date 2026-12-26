package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import net.minecraftforge.client.event.ClientPlayerNetworkEvent
import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.event.entity.EntityJoinLevelEvent
import net.minecraftforge.event.TickEvent
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext
import java.util.function.Consumer

internal fun onRegisterRenderers(context: FMLJavaModLoadingContext,
                                 register: (EntityRenderersEvent.RegisterRenderers) -> Unit) {
    EntityRenderersEvent.RegisterRenderers.getBus(context.modBusGroup).addListener { event ->
        register(event)
    }
}

internal fun registerForgeEvents(tick: () -> Unit) {
    // Observe without selecting the predicate overload that can cancel the join.
    EntityJoinLevelEvent.BUS.addListener(Consumer { event -> encounter(event.entity) })
    ClientPlayerNetworkEvent.LoggingOut.BUS.addListener { Config.instance.roster.disconnect() }
    TickEvent.ClientTickEvent.Post.BUS.addListener { tick() }
}
