package io.github.u2894638479.bahalo

import net.minecraftforge.fml.ModList

// Only check mod presence. Do not link a shader API.
internal fun irisInstalled() = ModList.isLoaded("iris") || ModList.isLoaded("oculus")

internal fun haloContainer() = ModList.getModContainerById("blue_archive_halo").orElseThrow()
