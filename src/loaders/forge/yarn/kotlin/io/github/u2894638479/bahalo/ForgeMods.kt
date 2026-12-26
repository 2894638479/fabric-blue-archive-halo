package io.github.u2894638479.bahalo

import net.minecraftforge.fml.ModList

// Only check mod presence. Do not link a shader API.
internal fun irisInstalled() = ModList.get().isLoaded("iris") || ModList.get().isLoaded("oculus")

internal fun haloContainer() = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
