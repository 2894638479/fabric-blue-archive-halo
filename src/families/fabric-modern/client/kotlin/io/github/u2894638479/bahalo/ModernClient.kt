package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.cache.maintainBeaconCache
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.Minecraft
import net.minecraft.client.player.AbstractClientPlayer
import net.minecraft.client.renderer.rendertype.RenderSetup
import net.minecraft.resources.Identifier
import org.slf4j.LoggerFactory

// Keep names across dimension changes, but clear them on disconnect.
internal fun encounter(entity: Any) {
    if (entity is AbstractClientPlayer) Config.instance.roster.encounter(entity.name.string)
}

internal fun endClientTick() = maintainBeaconCache(Minecraft.getInstance())

object Entry {
    const val id = "blue-archive-halo"
    val texture = Identifier.tryBuild(id, "textures/pure_white.png")!!
    val logger = LoggerFactory.getLogger(id)

    fun RenderSetup.modifyRenderSetup(textures: Map<String, RenderSetup.TextureBinding>) {
        if (textures["Sampler0"]?.location != texture) return
        configureHaloPipeline()
    }
}
