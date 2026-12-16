package io.github.u2894638479.bahalo

internal val activeHaloScreen: HaloScreen?
    get() = net.minecraft.client.Minecraft.getInstance().gui.screen()
