package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.maintainBeaconCache
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.MinecraftClient
import net.minecraft.client.network.AbstractClientPlayerEntity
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
