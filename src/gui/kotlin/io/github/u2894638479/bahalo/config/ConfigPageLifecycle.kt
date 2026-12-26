package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.clientHudHidden
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.dsl.local
import io.github.u2894638479.kotlinmcui.prop.getValue

private val editors = EditorSessions(
    save = { Config.save() },
    hudHidden = { clientHudHidden },
    setHudHidden = { clientHudHidden = it },
)

context(ctx: DslContext)
internal fun configPageLifecycle(gameScreen: Boolean) {
    val session by local { editors.open(gameScreen) }
    local.dispose { session.close() }
}
