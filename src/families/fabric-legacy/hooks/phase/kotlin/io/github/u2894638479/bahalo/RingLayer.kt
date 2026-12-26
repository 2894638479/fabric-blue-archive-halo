package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.RenderLayer.MultiPhase
import net.minecraft.client.render.RenderLayer.MultiPhaseParameters
import net.minecraft.client.render.RenderPhase
import net.minecraft.client.render.VertexFormat.DrawMode
import net.minecraft.client.render.VertexFormats
import java.util.*

// This older adapter already replaces the beam format with a position/color strip.
internal const val useBeaconQuads = false

internal fun ringLayer(): RenderLayer = RenderLayer.getBeaconBeam(Entry.texture, true)

fun MultiPhase.modifyMultiPhase(name: String?, phases: MultiPhaseParameters) {
    if (name != "beacon_beam") return
    if (phases.texture.id.orElse(null) != Entry.texture) return
    affectedOutline = Optional.empty()
    val config = Config.instance.special
    this.phases = MultiPhaseParameters.Builder()
        .cull(RenderPhase.ENABLE_CULLING)
        .lightmap(RenderPhase.DISABLE_LIGHTMAP)
        .program(beaconProgram())
        .texture(phases.texture)
        .transparency(if(config.transparency) RenderPhase.TRANSLUCENT_TRANSPARENCY else RenderPhase.GLINT_TRANSPARENCY)
        .writeMaskState(if(config.depthWrite) RenderPhase.WriteMaskState.ALL_MASK else RenderPhase.WriteMaskState.COLOR_MASK)
        .build(false)
    this.vertexFormat = VertexFormats.POSITION_COLOR
    this.drawMode = DrawMode.TRIANGLE_STRIP
    beginAction = Runnable { this.phases.phases.forEach(RenderPhase::startDrawing) }
    endAction = Runnable { this.phases.phases.forEach(RenderPhase::endDrawing) }
}
