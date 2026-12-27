package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.vertex.VertexFormat
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.config.RingInfo
import io.github.u2894638479.bahalo.config.isOpaquePlayerGroup
import net.minecraft.client.gl.RenderPipelines
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.VertexFormats
import net.minecraft.util.Identifier

// Iris maps vanilla pipelines by identity. A custom position/color layer loses
// the beam shader, so use the original layer and its full quad format together.
internal val useBeaconQuads = irisInstalled()

// Without a depth write some packs composite distant clouds over an opaque halo.
// Never turn an animated fade or a translucent sub-ring into an opaque strip.
internal fun playerRingLayer(rings: List<RingInfo>): RenderLayer =
    if (useBeaconQuads && Config.instance.special.depthWrite && rings.isOpaquePlayerGroup())
        vanillaRingLayer(translucent = false)
    else ringLayer()

// Immutable layers: switching settings never modifies a vanilla pipeline or a shared snippet.
private val layers = arrayOfNulls<RenderLayer>(4)

internal fun ringLayer(): RenderLayer {
    if (useBeaconQuads) return vanillaRingLayer(translucent = true)
    val options = Config.instance.special
    val key = (if (options.transparency) 1 else 0) or (if (options.depthWrite) 2 else 0)
    layers[key]?.let { return it }

    val pipeline = RenderPipelines.register(
        RenderPipeline.builder(RenderPipelines.POSITION_COLOR_SNIPPET)
            .withLocation(Identifier.of(Entry.id, "pipeline/ring_$key"))
            .withVertexFormat(VertexFormats.POSITION_COLOR, VertexFormat.DrawMode.TRIANGLE_STRIP)
            .withBlend(if (options.transparency) BlendFunction.TRANSLUCENT else BlendFunction.GLINT)
            .withDepthWrite(options.depthWrite)
            .build()
    )
    return createRingLayer("blue_archive_halo_$key", pipeline).also { layers[key] = it }
}
