package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import net.neoforged.bus.api.IEventBus
import net.neoforged.fml.ModList
import net.neoforged.fml.loading.FMLPaths
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent

internal fun irisInstalled() = ModList.get().isLoaded("iris")

internal val haloConfigDir get() = FMLPaths.CONFIGDIR.get()

internal object Client {
    fun register(modBus: IEventBus) {
        EVENT_BUS.addListener { event: EntityJoinLevelEvent -> encounter(event.entity) }
        EVENT_BUS.addListener { _: ClientPlayerNetworkEvent.LoggingOut -> Config.instance.roster.disconnect() }
        registerBeaconStage(modBus)
        // KotlinMCUI may install its host after mod construction. Headless has no screen.
        var registered = false
        onNeoClientTick {
            endClientTick()
            if (!registered && GuiEntry.canCreateScreen) {
                registerNeoConfigScreen()
                registered = true
            }
        }
    }
}
