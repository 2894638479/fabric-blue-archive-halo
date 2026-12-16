package io.github.u2894638479.bahalo.ui

import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.prop.StableRW
import io.github.u2894638479.kotlinmcui.backend.dslUtils
import io.github.u2894638479.kotlinmcui.dsl.root
import io.github.u2894638479.kotlinmcui.widget.Editors

internal typealias Scroller = io.github.u2894638479.kotlinmcui.scroll.Scroller
internal typealias Buttons = io.github.u2894638479.kotlinmcui.widget.Presets

context(ctx: DslContext)
internal val inWorld: Boolean get() = dslUtils.isInWorld

context(ctx: DslContext)
internal fun optionalTranslation(key: String) = dslUtils.translate(key)

context(ctx: DslContext)
internal var shareClipboard: String
    get() = root.rootUtils.clipboard
    set(value) { root.rootUtils.clipboard = value }

context(ctx: DslContext)
internal fun ColorModeButton(mode: StableRW<Mode>) {
    Editors.EnumButton(mode, "mode", id = "colorMode")
}
