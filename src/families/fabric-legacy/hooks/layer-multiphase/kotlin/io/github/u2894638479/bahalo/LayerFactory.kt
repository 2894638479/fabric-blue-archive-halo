package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.RenderPipeline
import net.minecraft.client.render.RenderLayer

internal fun createRingLayer(name: String, pipeline: RenderPipeline): RenderLayer =
    RenderLayer.of(name, 1536, false, true, pipeline, RenderLayer.MultiPhaseParameters.builder().build(false))

internal fun vanillaRingLayer(translucent: Boolean): RenderLayer =
    RenderLayer.getBeaconBeam(Entry.texture, translucent)
