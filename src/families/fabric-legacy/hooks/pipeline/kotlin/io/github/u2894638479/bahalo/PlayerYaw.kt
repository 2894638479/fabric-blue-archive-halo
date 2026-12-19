package io.github.u2894638479.bahalo

import net.minecraft.client.render.entity.state.PlayerEntityRenderState

internal fun playerYaw(player: PlayerEntityRenderState) = player.bodyYaw + player.relativeHeadYaw
