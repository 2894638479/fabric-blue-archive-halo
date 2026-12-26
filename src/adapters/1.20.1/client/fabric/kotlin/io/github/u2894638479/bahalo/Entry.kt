package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.maintainBeaconCache
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents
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
        ClientTickEvents.END_CLIENT_TICK.register(::maintainBeaconCache)
        WorldRenderEvents.AFTER_ENTITIES.register {
            val consumers = it.consumers() ?: return@register
            val matrices = it.matrixStack() ?: return@register
            matrices.push()
            try {
                val camera = it.camera().pos
                matrices.translate(-camera.x,-camera.y,-camera.z)
                ClientCacheBeaconsRenderer.render(it.world().time,it.tickDelta(),matrices,consumers)
            } finally {
                matrices.pop()
            }
        }
    }

    val texture = Identifier(id, "textures/pure_white.png")
    val logger = LoggerFactory.getLogger(id)
}
