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
import net.minecraft.client.render.GameRenderer
import net.minecraft.client.render.RenderLayer.MultiPhase
import net.minecraft.client.render.RenderLayer.MultiPhaseParameters
import net.minecraft.client.render.RenderPhase
import net.minecraft.client.render.VertexFormat.DrawMode
import net.minecraft.client.render.VertexFormats
import net.minecraft.util.Identifier
import net.minecraft.client.network.AbstractClientPlayerEntity
import org.slf4j.LoggerFactory
import java.util.*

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
                ClientCacheBeaconsRenderer.render(it.world().time, it.tickCounter().getTickDelta(false), matrix, consumers)
            } finally {
                matrix.pop()
            }
        }
    }

    val texture = Identifier.of(id, "textures/pure_white.png")
    val logger = LoggerFactory.getLogger(id)

    fun MultiPhase.modifyMultiPhase(name: String?, phases: MultiPhaseParameters) {
        if (name != "beacon_beam") return
        if (phases.texture.id.get() != texture) return
        affectedOutline = Optional.empty()
        val config = Config.instance.special
        this.phases = MultiPhaseParameters.Builder()
            .cull(RenderPhase.ENABLE_CULLING)
            .lightmap(RenderPhase.DISABLE_LIGHTMAP)
            .program(RenderPhase.ShaderProgram { GameRenderer.getRenderTypeBeaconBeamProgram() })
            .texture(phases.texture)
            .transparency(if(config.transparency) RenderPhase.TRANSLUCENT_TRANSPARENCY else RenderPhase.GLINT_TRANSPARENCY)
            .writeMaskState(if(config.depthWrite) RenderPhase.WriteMaskState.ALL_MASK else RenderPhase.WriteMaskState.COLOR_MASK)
            .build(false)
        this.vertexFormat = VertexFormats.POSITION_COLOR
        this.drawMode = DrawMode.TRIANGLE_STRIP
        beginAction = Runnable { this.phases.phases.forEach(RenderPhase::startDrawing) }
        endAction = Runnable { this.phases.phases.forEach(RenderPhase::endDrawing) }
    }
}
