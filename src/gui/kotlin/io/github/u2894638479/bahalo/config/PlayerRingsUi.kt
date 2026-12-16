package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.localPlayerName
import io.github.u2894638479.bahalo.ui.editor
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.context.scaled
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.Column
import io.github.u2894638479.kotlinmcui.dsl.ui.TextFlatten
import io.github.u2894638479.kotlinmcui.identity.refId
import io.github.u2894638479.kotlinmcui.math.Color
import io.github.u2894638479.kotlinmcui.modifier.Modifier
import io.github.u2894638479.kotlinmcui.modifier.padding

context(ctx: DslContext)
fun PlayerRings.editor(modifier: Modifier,hasBonus: Boolean) = Column(modifier,id = map.refId) {
    if(!Config.instance.special.enablePlayerHalos) {
        TextFlatten { translate("bahalo.ui.playerHalosDisabled").emit() }
        return@Column
    }
    val roster = Config.instance.roster
    val player = localPlayerName
    roster.names(player).editor(
        Modifier, { translate("bahalo.ui.ringsForPlayer", it) }, 0, { error("Players are discovered automatically") },
        Color.TRANSPARENT_WHITE, onRemove = roster::remove,
        removeKey = { if (roster.staysListed(it, player)) "bahalo.ui.reset" else "bahalo.ui.remove" }
    ) { name ->
        val list = roster.edit(name)
        val color = Color(200,100,200,60)
        val title = translate("bahalo.ui.ringsForPlayer", name)
        val limit = ringNum(hasBonus)
        val bounds = ringConstraint()
        shareButton(title, list, null, limit, bounds, onApplied = { roster.keep(name) }) {
            Config.instance.roster.current(name)
        }
        list.editor(Modifier, { translate("bahalo.ui.playerRing", list.indexOf(it) + 1) },
            limit, { defaultRings(hasBonus).last() }, color) {
            val label = translate("bahalo.ui.playerRing", list.indexOf(it) + 1)
            shareButton("$title · $label", list, it, limit, bounds, onApplied = { roster.keep(name) }) {
                Config.instance.roster.current(name)
            }
            it.editor(Modifier.padding(5.scaled), bounds, color.changeHSV(h = color.hFloat + 1/6f))
        }
    }
}
