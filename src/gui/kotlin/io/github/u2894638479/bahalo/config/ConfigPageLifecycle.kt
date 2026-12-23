package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.clientHudHidden
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.dsl.local
import io.github.u2894638479.kotlinmcui.prop.getValue

context(ctx: DslContext)
internal fun configPageLifecycle() {
    val hudHidden by local {
        clientHudHidden.also {
            clientHudHidden = true
        }
    }
    local.dispose {
        Config.save()
        clientHudHidden = hudHidden
    }
}
