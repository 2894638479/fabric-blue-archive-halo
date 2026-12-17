package io.github.u2894638479.bahalo

import net.minecraft.client.gl.ShaderProgramKeys
import net.minecraft.client.render.RenderPhase

const val BLOCK_ENTITY_PASS = "renderBlockEntities"

internal fun beaconProgram() = RenderPhase.ShaderProgram(ShaderProgramKeys.RENDERTYPE_BEACON_BEAM)
