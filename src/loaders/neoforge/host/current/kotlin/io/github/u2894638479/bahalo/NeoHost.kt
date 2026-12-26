package io.github.u2894638479.bahalo

import net.neoforged.api.distmarker.Dist
import net.neoforged.bus.api.IEventBus
import net.neoforged.fml.ModList
import net.neoforged.fml.common.Mod
import net.neoforged.neoforge.client.event.ClientTickEvent
import net.neoforged.neoforge.client.gui.IConfigScreenFactory
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS

@Mod(value = "blue_archive_halo", dist = [Dist.CLIENT])
class HaloMod(modBus: IEventBus) {
    init {
        Client.register(modBus)
    }
}

internal fun onNeoClientTick(tick: () -> Unit) {
    EVENT_BUS.addListener { _: ClientTickEvent.Post -> tick() }
}

internal fun registerNeoConfigScreen() {
    val container = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
    container.registerExtensionPoint(IConfigScreenFactory::class.java) {
        IConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
    }
}
