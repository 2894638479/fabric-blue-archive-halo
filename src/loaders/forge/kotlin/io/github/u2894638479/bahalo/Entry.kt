package io.github.u2894638479.bahalo

import net.minecraftforge.fml.common.Mod
import net.minecraftforge.fml.loading.FMLEnvironment
import net.minecraftforge.fml.loading.FMLPaths
import net.minecraftforge.api.distmarker.Dist
import net.minecraftforge.client.ConfigScreenHandler.ConfigScreenFactory
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

internal val haloConfigDir get() = FMLPaths.CONFIGDIR.get()

@Mod("blue_archive_halo")
class HaloMod(context: FMLJavaModLoadingContext) {
    init {
        if (FMLEnvironment.dist == Dist.CLIENT) Client.register(context)
    }
}

private object Client {
    fun register(context: FMLJavaModLoadingContext) {
        registerBeaconStage(context)
        // KotlinMCUI may install its host after mod construction. Headless has no screen.
        var registered = false
        registerForgeEvents {
            endClientTick()
            if (!registered && GuiEntry.canCreateScreen) {
                val container = haloContainer()
                container.registerExtensionPoint(ConfigScreenFactory::class.java) {
                    ConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
                }
                registered = true
            }
        }
    }
}
