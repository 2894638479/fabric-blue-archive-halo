package io.github.u2894638479.bahalo

import net.minecraft.client.Minecraft

internal typealias HaloScreen = net.minecraft.client.gui.screens.Screen

internal var clientHudHidden: Boolean
    get() = Minecraft.getInstance().haloHudHidden
    set(value) { Minecraft.getInstance().haloHudHidden = value }

internal val localPlayerName: String
    get() {
        val client = Minecraft.getInstance()
        return client.player?.name?.string ?: client.user.name
    }
