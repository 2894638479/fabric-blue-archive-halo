package io.github.u2894638479.bahalo

import net.minecraft.client.render.GameRenderer
import net.minecraft.client.render.RenderPhase

const val BLOCK_ENTITY_PASS = "render"

internal fun beaconProgram() = RenderPhase.ShaderProgram { GameRenderer.getRenderTypeBeaconBeamProgram() }
