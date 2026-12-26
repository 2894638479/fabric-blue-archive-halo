package io.github.u2894638479.bahalo.config

internal fun checkEditorSessions() {
    var saves = 0
    val external = EditorSessions({ saves++ }, { error("HUD read") }, { error("HUD write") })
    val page = external.open(gameScreen = false)
    check(saves == 0)
    page.close()
    page.close()
    check(saves == 1)

    var hidden = false
    val screens = EditorSessions({ saves++ }, { hidden }, { hidden = it })
    val first = screens.open(true)
    val second = screens.open(true)
    check(hidden && saves == 1)
    first.close()
    first.close()
    check(hidden && saves == 2)
    second.close()
    check(!hidden && saves == 3)

    hidden = true
    screens.open(true).close()
    check(hidden && saves == 4)

    hidden = false
    val failing = EditorSessions({ error("save failed") }, { hidden }, { hidden = it })
    val failed = failing.open(true)
    check(hidden)
    check(runCatching { failed.close() }.exceptionOrNull()?.message == "save failed")
    check(!hidden)
    failed.close()
}
