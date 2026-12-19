package io.github.u2894638479.bahalo

import net.minecraft.client.render.RenderTickCounter

internal fun tickProgress(counter: RenderTickCounter): Float = counter.getTickProgress(false)
