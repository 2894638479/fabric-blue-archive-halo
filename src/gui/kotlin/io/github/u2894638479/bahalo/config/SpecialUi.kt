package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.ui.BoolConfig
import io.github.u2894638479.bahalo.ui.SliderConfig
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.TextAutoFold
import io.github.u2894638479.kotlinmcui.dsl.ui.Column
import io.github.u2894638479.kotlinmcui.dsl.ui.Row
import io.github.u2894638479.kotlinmcui.modifier.Modifier

context(ctx: DslContext)
fun Special.editor(modifier: Modifier = Modifier, hasBonus: Boolean) = Column(modifier, id = this) {
    Row {
        BoolConfig(::transparency)
        BoolConfig(::depthWrite)
    }

    Row {
        BoolConfig(::clientCache)
        if(clientCache) BoolConfig(::combineBeacon)
    }

    if(clientCache && combineBeacon) SliderConfig(1.0..10.0,::combineRadius)

    Row {
        if (hasBonus) {
            // Switching off while over capacity would truncate lists on the next Config.save().
            val config = Config.instance
            val excess = bonus && (config.players.values.any { it.size > config.players.ringNum(false) } ||
                config.levels.any { (level, rings) -> rings.size > config.levels.ringNum(level, false) })
            if (excess) TextAutoFold { translate("bahalo.share.bonusLocked").emit() }
            else BoolConfig(::bonus)
        }
        SliderConfig(0.0..3000.0, ::extraFarPlane)
    }

    Row {
        SliderConfig(10.0..300.0, ::lodPrecision)
        SliderConfig(3..24, ::columnSides)
    }

    Row {
        BoolConfig(::enableBeaconHalos)
        BoolConfig(::enablePlayerHalos)
    }
}
