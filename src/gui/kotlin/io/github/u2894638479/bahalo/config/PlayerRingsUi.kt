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
        list.editor(Modifier, { translate("bahalo.ui.playerRing",list.indexOf(it)) },
            ringNum(hasBonus),{ defaultRings(hasBonus).last() },color
        ) {
            it.changer(Modifier,ringConstraint()) { new -> list[list.indexOf(it)] = new }
            it.editor(Modifier.padding(5.scaled), ringConstraint(),color.changeHSV(h = color.hFloat + 1/6f))
        }
    }
}
