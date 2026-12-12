package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.ConfigPage
import io.github.u2894638479.kotlinmcui.backend.dslBackend
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.entry.DslEntryGui
import io.github.u2894638479.kotlinmcui.image.ImageHolder
import io.github.u2894638479.kotlinmcui.math.px
import net.minecraft.client.gui.screens.Screen

object GuiEntry : DslEntryGui {
    override val name = "Blue Archive Halo"
    override val id = Entry.id
    override val icon = ImageHolder("$id:icon.png", 16.px, 16.px)

    fun createScreen(): Screen = dslBackend.create(name) { ConfigPage(false) }.screen as Screen

    context(ctx: DslContext)
    override fun content() { ConfigPage(true) }
}
