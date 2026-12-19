package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.registerBeaconCacheMaintenance
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import io.github.u2894638479.bahalo.render.ClientCacheBeaconsRenderer
import net.fabricmc.api.ClientModInitializer
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientEntityEvents
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents
import net.fabricmc.fabric.impl.client.rendering.BlockEntityRendererRegistryImpl
import net.minecraft.block.entity.BlockEntityType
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
        BlockEntityRendererRegistryImpl.register(
            BlockEntityType.BEACON,
            ::BeaconHaloRenderer
        )
        registerBeaconCacheMaintenance()
        WorldRenderEvents.AFTER_ENTITIES.register {
            val matrix = it.matrixStack() ?: return@register
            val consumers = it.consumers() ?: return@register
            matrix.push()
            try {
                val camera = it.camera().pos
                matrix.translate(-camera.x, -camera.y, -camera.z)
                ClientCacheBeaconsRenderer.render(it.world().time, tickProgress(it.tickCounter()), matrix, consumers)
            } finally {
                matrix.pop()
            }
        }
    }

    val texture = Identifier.of(id, "textures/pure_white.png")
    val logger = LoggerFactory.getLogger(id)
}
