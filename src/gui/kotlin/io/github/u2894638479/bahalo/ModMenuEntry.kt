package io.github.u2894638479.bahalo

import com.terraformersmc.modmenu.api.ConfigScreenFactory
import com.terraformersmc.modmenu.api.ModMenuApi
import net.fabricmc.loader.api.FabricLoader

object ModMenuEntry : ModMenuApi {
    override fun getModConfigScreenFactory(): ConfigScreenFactory<*> {
        val loader = FabricLoader.getInstance()
        if (!loader.isModLoaded("kotlinmcui") || !loader.isModLoaded("kotlinmcuibackend")) {
            return super.getModConfigScreenFactory()
        }
        return ConfigScreenFactory { GuiEntry.createScreen() }
    }
}
