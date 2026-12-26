package io.github.u2894638479.bahalo

import net.neoforged.api.distmarker.Dist
import net.neoforged.bus.api.IEventBus
import net.neoforged.fml.ModList
import net.neoforged.fml.common.Mod
import net.neoforged.fml.loading.FMLEnvironment
import net.neoforged.neoforge.client.ConfigScreenHandler.ConfigScreenFactory
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS
import net.neoforged.neoforge.event.TickEvent

// FML 2 has no @Mod(dist = ...). Do not resolve client classes on a server.
@Mod("blue_archive_halo")
class HaloMod(modBus: IEventBus) {
    init {
        if (FMLEnvironment.dist == Dist.CLIENT) Client.register(modBus)
    }
}

internal fun onNeoClientTick(tick: () -> Unit) {
    EVENT_BUS.addListener { event: TickEvent.ClientTickEvent ->
        if (event.phase == TickEvent.Phase.END) tick()
    }
}

internal fun registerNeoConfigScreen() {
    val container = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
    container.registerExtensionPoint(ConfigScreenFactory::class.java) {
        ConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
    }
}
