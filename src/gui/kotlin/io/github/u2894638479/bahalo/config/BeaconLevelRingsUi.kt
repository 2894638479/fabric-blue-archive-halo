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
fun BeaconLevelRings.editor(modifier: Modifier, bonus: Boolean) = Column(modifier,id = map.refId) {
    if(!Config.instance.special.enableBeaconHalos) {
        TextFlatten { translate("bahalo.ui.beaconHalosDisabled").emit() }
        return@Column
    }
    map.keys.editor(Modifier, { translate("bahalo.ui.ringsForBeacon",it) },0,{error("")},Color.TRANSPARENT_WHITE) { level ->
        val list = map[level] ?: return@editor
        val color = Color(200,100,200,60)
        val title = translate("bahalo.ui.ringsForBeacon", level)
        val limit = ringNum(level, bonus)
        val bounds = ringConstraint(level, bonus)
        shareButton(title, list, null, limit, bounds) { Config.instance.levels.map[level] }
        list.editor(Modifier, { translate("bahalo.ui.beaconRing", list.indexOf(it) + 1) },
            limit, { defaultRings(level, bonus).last() }, color) {
            val label = translate("bahalo.ui.beaconRing", list.indexOf(it) + 1)
            shareButton("$title · $label", list, it, limit, bounds) { Config.instance.levels.map[level] }
            it.editor(Modifier.padding(5.scaled), bounds, color.changeHSV(h = color.hFloat + 1/6f))
        }
    }
}
