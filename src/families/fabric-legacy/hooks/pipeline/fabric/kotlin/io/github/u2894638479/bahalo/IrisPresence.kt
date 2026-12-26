package io.github.u2894638479.bahalo

import net.fabricmc.loader.api.FabricLoader

internal fun irisInstalled() = FabricLoader.getInstance().isModLoaded("iris")
