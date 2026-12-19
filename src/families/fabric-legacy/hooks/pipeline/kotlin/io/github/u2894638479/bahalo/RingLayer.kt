package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.vertex.VertexFormat
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.client.gl.RenderPipelines
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.VertexFormats
import net.minecraft.util.Identifier

// Immutable layers: switching settings never modifies a vanilla pipeline or a shared snippet.
private val layers = arrayOfNulls<RenderLayer>(4)

internal fun ringLayer(): RenderLayer {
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
    return RenderLayer.of(
        "blue_archive_halo_$key", 1536, false, true, pipeline,
        RenderLayer.MultiPhaseParameters.builder().build(false)
    ).also { layers[key] = it }
}
