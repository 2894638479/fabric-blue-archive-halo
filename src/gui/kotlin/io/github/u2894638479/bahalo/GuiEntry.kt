package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.ConfigPage
import io.github.u2894638479.kotlinmcui.backend.dslUtils
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.entry.DslEntryGui
import io.github.u2894638479.kotlinmcui.image.ImageHolder
import io.github.u2894638479.kotlinmcui.image.ImageSource
import io.github.u2894638479.kotlinmcui.math.px

object GuiEntry : DslEntryGui {
    override val name = "Blue Archive Halo"
    override val id = Entry.id
    override val icon = ImageHolder(ImageSource.Resource("$id:icon.png"), 16.px, 16.px)

    // Mod Menu can register before the game screen factory exists. Ask Core only on open.
    fun createScreen(): HaloScreen? =
        dslUtils.screenFactory?.create(name) { ConfigPage() }?.screen as? HaloScreen

    context(ctx: DslContext)
    override fun gui() { ConfigPage() }
}
