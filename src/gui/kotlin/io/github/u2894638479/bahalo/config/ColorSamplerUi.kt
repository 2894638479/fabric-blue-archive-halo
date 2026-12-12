package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.ui.ColorEdit
import io.github.u2894638479.bahalo.ui.SliderConfig
import io.github.u2894638479.bahalo.ui.simpleTooltip
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.context.scaled
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.*
import io.github.u2894638479.kotlinmcui.identity.refId
import io.github.u2894638479.kotlinmcui.math.Color
import io.github.u2894638479.kotlinmcui.modifier.Modifier
import io.github.u2894638479.kotlinmcui.modifier.padding
import io.github.u2894638479.kotlinmcui.modifier.weight
import io.github.u2894638479.kotlinmcui.prop.property
import io.github.u2894638479.kotlinmcui.prop.remap
import io.github.u2894638479.kotlinmcui.container.DslChild

context(ctx: DslContext)
fun ColorSampler.editor(modifier: Modifier): DslChild = when (this) {
    is ColorSampler.Sample -> editor(modifier)
    is ColorSampler.Fixed -> editor(modifier)
}

context(ctx: DslContext)
private fun ColorSampler.Sample.editor(modifier: Modifier) = Column(modifier, id = this) {
    Row(Modifier.padding(2.scaled)) {
        TextFlatten(Modifier.weight(0.0)) { "${translate("bahalo.conf.height")}:".emit() }
        EditableText(Modifier, ::height.property.remap({ it.toString() }, { it.toIntOrNull() ?: height })) {}
    }.editBoxBackground(padding = 3.scaled)
    SliderConfig(0..50, ::height)
}.simpleTooltip(translate(textKey), translate("$textKey.desc"))

context(ctx: DslContext)
private fun ColorSampler.Fixed.editor(modifier: Modifier) = ColorEdit(
    modifier,
    ::color.property.remap({ Color(it.rgbaInt) }, { HaloColor(it.rgbaInt) }),
    refId
)
