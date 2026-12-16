package io.github.u2894638479.bahalo

internal val activeHaloScreen: HaloScreen?
    get() = net.minecraft.client.MinecraftClient.getInstance().currentScreen
