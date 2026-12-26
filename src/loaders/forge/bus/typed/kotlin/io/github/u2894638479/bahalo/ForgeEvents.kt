package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraftforge.client.event.ClientPlayerNetworkEvent
import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.event.entity.EntityJoinLevelEvent
import net.minecraftforge.event.TickEvent
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext
import java.util.function.Consumer

internal fun registerForgeEvents(context: FMLJavaModLoadingContext, tick: () -> Unit) {
    EntityRenderersEvent.RegisterRenderers.getBus(context.modBusGroup).addListener { event ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
    }
    // Observe without selecting the predicate overload that can cancel the join.
    EntityJoinLevelEvent.BUS.addListener(Consumer { event -> encounter(event.entity) })
    ClientPlayerNetworkEvent.LoggingOut.BUS.addListener { Config.instance.roster.disconnect() }
    TickEvent.ClientTickEvent.Post.BUS.addListener { tick() }
}
