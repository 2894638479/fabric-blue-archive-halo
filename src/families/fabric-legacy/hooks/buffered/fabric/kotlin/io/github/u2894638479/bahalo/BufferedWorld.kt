package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import io.github.u2894638479.bahalo.render.ClientCacheBeaconsRenderer
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents
import net.fabricmc.fabric.impl.client.rendering.BlockEntityRendererRegistryImpl
import net.minecraft.block.entity.BlockEntityType

internal fun registerBeaconRenderers() {
    BlockEntityRendererRegistryImpl.register(BlockEntityType.BEACON, ::BeaconHaloRenderer)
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
