package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.maintainBeaconCache
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.ClientCacheBeaconsRenderer
import net.minecraft.client.MinecraftClient
import net.minecraft.client.network.AbstractClientPlayerEntity
import net.minecraft.client.render.Camera
import net.minecraft.client.util.math.MatrixStack
import net.minecraft.util.Identifier
import org.slf4j.LoggerFactory

object Entry {
    const val id = "blue-archive-halo"
    val logger = LoggerFactory.getLogger(id)
    val texture = requireNotNull(Identifier.of(id, "textures/pure_white.png"))
}

internal fun encounter(entity: Any) {
    if (entity is AbstractClientPlayerEntity) Config.instance.roster.encounter(entity.name.string)
}

internal fun endClientTick() = maintainBeaconCache(MinecraftClient.getInstance())

internal fun renderCachedBeacons(stack: MatrixStack?, camera: Camera, partialTick: Float) {
    if (stack == null) return
    val client = MinecraftClient.getInstance()
    val world = client.world ?: return
    stack.push()
    try {
        val pos = camera.pos
        stack.translate(-pos.x, -pos.y, -pos.z)
        ClientCacheBeaconsRenderer.render(world.time, partialTick, stack, client.bufferBuilders.entityVertexConsumers)
    } finally {
        stack.pop()
    }
}
