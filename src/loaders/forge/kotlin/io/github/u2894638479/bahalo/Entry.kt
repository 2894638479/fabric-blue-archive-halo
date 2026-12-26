package io.github.u2894638479.bahalo

import net.minecraftforge.fml.ModList
import net.minecraftforge.fml.common.Mod
import net.minecraftforge.fml.loading.FMLEnvironment
import net.minecraftforge.fml.loading.FMLPaths
import net.minecraftforge.api.distmarker.Dist
import net.minecraftforge.client.ConfigScreenHandler.ConfigScreenFactory
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

// Only the pipeline adapters use this. No shader API or mandatory dependency.
internal fun irisInstalled() = ModList.get().let { it.isLoaded("iris") || it.isLoaded("oculus") }

internal val haloConfigDir get() = FMLPaths.CONFIGDIR.get()

@Mod("blue_archive_halo")
class HaloMod(context: FMLJavaModLoadingContext) {
    init {
        if (FMLEnvironment.dist == Dist.CLIENT) Client.register(context)
    }
}

private object Client {
    fun register(context: FMLJavaModLoadingContext) {
        registerBeaconStage()
        // KotlinMCUI may install its host after mod construction. Headless has no screen.
        var registered = false
        registerForgeEvents(context) {
            endClientTick()
            if (!registered && GuiEntry.canCreateScreen) {
                val container = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
                container.registerExtensionPoint(ConfigScreenFactory::class.java) {
                    ConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
                }
                registered = true
            }
        }
    }
}
