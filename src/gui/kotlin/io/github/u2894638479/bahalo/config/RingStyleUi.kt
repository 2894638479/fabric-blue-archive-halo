package io.github.u2894638479.bahalo.config

import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.dsl.ui.Column
import io.github.u2894638479.kotlinmcui.dsl.ui.Row
import io.github.u2894638479.kotlinmcui.math.Measure
import io.github.u2894638479.kotlinmcui.modifier.Modifier
import io.github.u2894638479.kotlinmcui.modifier.height
import io.github.u2894638479.bahalo.ui.SliderConfig
import io.github.u2894638479.kotlinmcui.identity.refId
import io.github.u2894638479.kotlinmcui.container.DslChild

context(ctx: DslContext)
fun RingStyle.editor(modifier: Modifier = Modifier): DslChild = when (this) {
    is RingStyle.Radar -> editor(modifier)
    is RingStyle.Pulse -> editor(modifier)
}

context(ctx: DslContext)
private fun RingStyle.Radar.editor(modifier: Modifier) = Column(modifier, id = refId) {
    Row {
        SliderConfig(0.0..maxAlpha, ::minAlpha)
        SliderConfig(minAlpha..1.0, ::maxAlpha)
    }
    Row { SliderConfig(0.0..1.0, ::length) }
}

context(ctx: DslContext)
private fun RingStyle.Pulse.editor(modifier: Modifier) = Column(modifier, id = refId) {
    Row {
        SliderConfig(0.0..maxAlpha, ::minAlpha)
        SliderConfig(minAlpha..1.0, ::maxAlpha)
    }
    Row(Modifier.height(Measure.AUTO_MIN)) { SliderConfig(2..33, ::count) }
}
