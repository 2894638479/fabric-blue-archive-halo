package io.github.u2894638479.bahalo.ui

import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.prop.StableRW
import io.github.u2894638479.kotlinmcui.dsl.backend
import io.github.u2894638479.kotlinmcui.dsl.dataStore
import io.github.u2894638479.kotlinmcui.utils.Config

internal typealias Scroller = io.github.u2894638479.kotlinmcui.math.Scroller
internal typealias Buttons = io.github.u2894638479.kotlinmcui.utils.Simple

context(ctx: DslContext)
internal val inWorld: Boolean get() = backend.isInWorld

context(ctx: DslContext)
internal fun optionalTranslation(key: String) = backend.translate(key)

context(ctx: DslContext)
internal var shareClipboard: String
    get() = dataStore.backend.clipBoard
    set(value) { dataStore.backend.clipBoard = value }

context(ctx: DslContext)
internal fun ColorModeButton(mode: StableRW<Mode>) {
    Config.EnumButton(mode, "mode") {}
}
