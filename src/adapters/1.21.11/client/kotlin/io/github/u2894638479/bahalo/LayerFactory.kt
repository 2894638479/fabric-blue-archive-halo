package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.RenderPipeline
import net.minecraft.client.render.RenderLayer
import net.minecraft.client.render.RenderLayers
import net.minecraft.client.render.RenderSetup

internal fun createRingLayer(name: String, pipeline: RenderPipeline): RenderLayer =
    RenderLayer.of(name, RenderSetup.builder(pipeline).expectedBufferSize(1536).translucent().build())

internal fun vanillaRingLayer(translucent: Boolean): RenderLayer =
    RenderLayers.beaconBeam(Entry.texture, translucent)
