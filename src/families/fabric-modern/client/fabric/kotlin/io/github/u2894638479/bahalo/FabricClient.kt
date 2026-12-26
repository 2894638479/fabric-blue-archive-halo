package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.fabricmc.api.ClientModInitializer
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientEntityEvents
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents
import net.fabricmc.fabric.impl.client.rendering.BlockEntityRendererRegistryImpl
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents
import net.fabricmc.loader.api.FabricLoader

internal fun irisInstalled() = FabricLoader.getInstance().isModLoaded("iris")

object FabricClient : ClientModInitializer {
    override fun onInitializeClient() {
        ClientEntityEvents.ENTITY_LOAD.register { entity, _ -> encounter(entity) }
        ClientPlayConnectionEvents.DISCONNECT.register { _, _ -> Config.instance.roster.disconnect() }
        BlockEntityRendererRegistryImpl.register(haloBeaconType) { BeaconHaloRenderer() }
        ClientTickEvents.END_CLIENT_TICK.register { endClientTick() }
    }
}
