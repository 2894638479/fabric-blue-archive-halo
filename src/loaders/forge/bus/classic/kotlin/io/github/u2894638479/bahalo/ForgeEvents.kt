package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraftforge.client.event.ClientPlayerNetworkEvent
import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.event.entity.EntityJoinLevelEvent
import net.minecraftforge.event.TickEvent
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext
import net.minecraftforge.common.MinecraftForge.EVENT_BUS

internal fun registerForgeEvents(context: FMLJavaModLoadingContext, tick: () -> Unit) {
    context.modEventBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
    }
    EVENT_BUS.addListener { event: EntityJoinLevelEvent -> encounter(event.entity) }
    EVENT_BUS.addListener { _: ClientPlayerNetworkEvent.LoggingOut -> Config.instance.roster.disconnect() }
    EVENT_BUS.addListener { event: TickEvent.ClientTickEvent ->
        if (event.phase == TickEvent.Phase.END) tick()
    }
}
