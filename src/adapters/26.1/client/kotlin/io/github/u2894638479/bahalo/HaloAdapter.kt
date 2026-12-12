package io.github.u2894638479.bahalo

import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.pipeline.DepthStencilState
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.platform.CompareOp
import net.minecraft.client.Minecraft
import net.minecraft.client.renderer.RenderPipelines
import net.minecraft.world.level.block.entity.BlockEntityType
import java.util.Optional

internal val haloBeaconType get() = BlockEntityType.BEACON

internal var Minecraft.haloHudHidden: Boolean
    get() = options.hideGui
    set(value) { options.hideGui = value }

internal fun legacyHaloPipeline(blend: BlendFunction, colorMask: Int): RenderPipeline =
    RenderPipeline.builder(RenderPipelines.BEACON_BEAM_SNIPPET)
        .withLocation("pipeline/bahalo")
        .withDepthStencilState(DepthStencilState(CompareOp.LESS_THAN_OR_EQUAL, false))
        .withColorTargetState(ColorTargetState(Optional.of(blend), colorMask))
        .build()
