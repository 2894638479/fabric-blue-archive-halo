package io.github.u2894638479.bahalo

import com.terraformersmc.modmenu.api.ConfigScreenFactory
import com.terraformersmc.modmenu.api.ModMenuApi
import io.github.u2894638479.kotlinmcui.backend.dslUtils
import net.fabricmc.loader.api.FabricLoader
import net.fabricmc.loader.api.SemanticVersion

object ModMenuEntry : ModMenuApi {
    private val factory = ConfigScreenFactory { GuiEntry.createScreen() }

    // Mod Menu 16+ recognizes its default factory as "no settings". Older
    // versions keep the first factory, so it must resolve the screen on click.
    private val delayed = FabricLoader.getInstance().getModContainer("modmenu").orElseThrow()
        .metadata.version.let { it is SemanticVersion && it.getVersionComponent(0) >= 16 }

    override fun getModConfigScreenFactory(): ConfigScreenFactory<*> =
        if (delayed) super.getModConfigScreenFactory() else factory

    // The menu queries providers after the game window has been created.
    override fun getProvidedConfigScreenFactories(): Map<String, ConfigScreenFactory<*>> =
        if (delayed && dslUtils.screenFactory != null) mapOf(Entry.id to factory) else emptyMap()
}
