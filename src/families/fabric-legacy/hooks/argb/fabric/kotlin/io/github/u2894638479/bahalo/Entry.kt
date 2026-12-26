package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.maintainBeaconCache
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents
import io.github.u2894638479.bahalo.config.Config
import net.fabricmc.api.ClientModInitializer
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientEntityEvents
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents
import net.minecraft.util.Identifier
import net.minecraft.client.network.AbstractClientPlayerEntity
import org.slf4j.LoggerFactory

object Entry: ClientModInitializer {
    const val id = "blue-archive-halo"
    override fun onInitializeClient() {
        // Players can leave view before the editor opens. Keep names across dimension
        // changes, but never carry unedited encounters to the next connection.
        ClientEntityEvents.ENTITY_LOAD.register { entity, _ ->
            if (entity is AbstractClientPlayerEntity) Config.instance.roster.encounter(entity.name.string)
        }
        ClientPlayConnectionEvents.DISCONNECT.register { _, _ -> Config.instance.roster.disconnect() }
        ClientTickEvents.END_CLIENT_TICK.register(::maintainBeaconCache)
        registerBeaconRenderers()
    }

    val texture = Identifier.of(id, "textures/pure_white.png")
    val logger = LoggerFactory.getLogger(id)
}
