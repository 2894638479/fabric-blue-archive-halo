package io.github.u2894638479.bahalo.config

// The editor owns persistence; only an in-game screen owns the Minecraft HUD.
// Two screens can overlap while one entry point hands off to another.
internal class EditorSessions(
    private val save: () -> Unit,
    private val hudHidden: () -> Boolean,
    private val setHudHidden: (Boolean) -> Unit,
) {
    private var screens = 0
    private var previousHud = false

    fun open(gameScreen: Boolean): AutoCloseable {
        if (gameScreen) {
            if (screens == 0) {
                previousHud = hudHidden()
                setHudHidden(true)
            }
            screens++
        }
        var closed = false
        return AutoCloseable {
            if (!closed) {
                closed = true
                try {
                    save()
                } finally {
                    if (gameScreen && --screens == 0) setHudHidden(previousHud)
                }
            }
        }
    }
}
