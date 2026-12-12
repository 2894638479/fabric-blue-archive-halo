package io.github.u2894638479.bahalo

import com.mojang.blaze3d.GpuFormat
import com.mojang.blaze3d.pipeline.BlendFunction
import com.mojang.blaze3d.pipeline.ColorTargetState
import com.mojang.blaze3d.pipeline.DepthStencilState
import com.mojang.blaze3d.pipeline.RenderPipeline
import com.mojang.blaze3d.platform.CompareOp
import net.minecraft.client.Minecraft
import net.minecraft.client.renderer.RenderPipelines
import net.minecraft.world.level.block.entity.BlockEntityTypes
import java.util.Optional

internal val haloBeaconType get() = BlockEntityTypes.BEACON

internal var Minecraft.haloHudHidden: Boolean
    get() = gui.hud.isHidden
    set(value) { gui.hud.isHidden = value }

internal fun legacyHaloPipeline(blend: BlendFunction, colorMask: Int): RenderPipeline =
    RenderPipeline.builder(RenderPipelines.BEACON_BEAM_SNIPPET)
        .withLocation("pipeline/bahalo")
        .withDepthStencilState(DepthStencilState(CompareOp.GREATER_THAN_OR_EQUAL, false))
        .withColorTargetState(ColorTargetState(Optional.of(blend), GpuFormat.RGBA8_UNORM, colorMask))
        .build()
