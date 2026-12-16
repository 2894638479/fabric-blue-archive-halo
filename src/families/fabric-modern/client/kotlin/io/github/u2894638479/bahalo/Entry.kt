package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.registerBeaconCacheMaintenance
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.fabricmc.api.ClientModInitializer
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientEntityEvents
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents
import net.fabricmc.fabric.impl.client.rendering.BlockEntityRendererRegistryImpl
import net.minecraft.client.renderer.rendertype.RenderSetup
import net.minecraft.resources.Identifier
import net.minecraft.client.player.AbstractClientPlayer
import org.slf4j.LoggerFactory

object Entry : ClientModInitializer {
    const val id = "blue-archive-halo"

    override fun onInitializeClient() {
        // Players can leave view before the editor opens. Keep names across dimension
        // changes, but never carry unedited encounters to the next connection.
        ClientEntityEvents.ENTITY_LOAD.register { entity, _ ->
            if (entity is AbstractClientPlayer) Config.instance.roster.encounter(entity.name.string)
        }
        ClientPlayConnectionEvents.DISCONNECT.register { _, _ -> Config.instance.roster.disconnect() }
        BlockEntityRendererRegistryImpl.register(
            haloBeaconType,
            { BeaconHaloRenderer() }
        )
        registerBeaconCacheMaintenance()
    }

    val texture = Identifier.tryBuild(id, "textures/pure_white.png")!!
    val logger = LoggerFactory.getLogger(id)

    fun RenderSetup.modifyRenderSetup(textures: Map<String, RenderSetup.TextureBinding>) {
        if (textures["Sampler0"]?.location != texture) return
        configureHaloPipeline()
    }
}
