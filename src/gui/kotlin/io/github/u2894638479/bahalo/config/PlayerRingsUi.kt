package io.github.u2894638479.bahalo.config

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
    map.keys.editor(Modifier,{ translate("bahalo.ui.ringsForPlayer",it) },0,{error("")},Color.TRANSPARENT_WHITE) { name ->
        val list = map[name] ?: return@editor
        val color = Color(200,100,200,60)
        val title = translate("bahalo.ui.ringsForPlayer", name)
        val limit = ringNum(hasBonus)
        val bounds = ringConstraint()
        shareButton(title, list, null, limit, bounds) { Config.instance.players.map[name] }
        list.editor(Modifier, { translate("bahalo.ui.playerRing", list.indexOf(it) + 1) },
            limit, { defaultRings(hasBonus).last() }, color) {
            val label = translate("bahalo.ui.playerRing", list.indexOf(it) + 1)
            shareButton("$title · $label", list, it, limit, bounds) { Config.instance.players.map[name] }
            it.editor(Modifier.padding(5.scaled), bounds, color.changeHSV(h = color.hFloat + 1/6f))
        }
    }
}
