package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.activeHaloScreen
import io.github.u2894638479.bahalo.clientHudHidden
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.dsl.local
import io.github.u2894638479.kotlinmcui.prop.getValue
import net.fabricmc.fabric.api.client.screen.v1.ScreenEvents
import net.fabricmc.fabric.api.event.Event

// alpha.32's local.dispose does not refresh its frame stamp. It runs during rendering,
// not just on close. Bind to the actual Fabric screen instead, including the Core entry.
context(ctx: DslContext)
internal fun configPageLifecycle() {
    val session by local { ConfigPageSession() }
    session.show()
}

private class ConfigPageSession {
    private var removal: Event<ScreenEvents.Remove>? = null
    private var originalHud: Boolean? = null

    fun show() {
        val event = ScreenEvents.remove(activeHaloScreen ?: return)
        if (event !== removal) {
            removal = event
            event.register { if (removal === event) leave() }
        }
        // A child page can temporarily replace this screen and return to it.
        if (originalHud == null) {
            originalHud = clientHudHidden
            clientHudHidden = true
        }
    }

    private fun leave() {
        val previous = originalHud ?: return
        originalHud = null
        clientHudHidden = previous
        Config.save()
    }
}
