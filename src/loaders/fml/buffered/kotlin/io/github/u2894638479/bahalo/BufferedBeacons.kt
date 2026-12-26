package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.ClientCacheBeaconsRenderer
import net.minecraft.client.MinecraftClient
import net.minecraft.client.render.Camera
import net.minecraft.client.util.math.MatrixStack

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
