package io.github.u2894638479.bahalo

import net.minecraft.client.MinecraftClient

internal typealias HaloScreen = net.minecraft.client.gui.screen.Screen

internal var clientHudHidden: Boolean
    get() = MinecraftClient.getInstance().options.hudHidden
    set(value) { MinecraftClient.getInstance().options.hudHidden = value }

internal val localPlayerName: String
    get() {
        val client = MinecraftClient.getInstance()
        return client.player?.name?.string ?: client.session.username
    }
