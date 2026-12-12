package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.config.RingInfo.Constraint.Companion.contains
import io.github.u2894638479.bahalo.ui.BoolConfig
import io.github.u2894638479.bahalo.ui.MyBackground
import io.github.u2894638479.bahalo.ui.SliderConfig
import io.github.u2894638479.bahalo.ui.editor
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.context.scaled
import io.github.u2894638479.kotlinmcui.dsl.decorator.animateHeight
import io.github.u2894638479.kotlinmcui.dsl.decorator.clickable
import io.github.u2894638479.kotlinmcui.dsl.decorator.renderScissor
import io.github.u2894638479.kotlinmcui.dsl.showScreen
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.*
import io.github.u2894638479.kotlinmcui.math.Color
import io.github.u2894638479.kotlinmcui.math.Measure
import io.github.u2894638479.kotlinmcui.modifier.*
import io.github.u2894638479.kotlinmcui.container.DslChild
import io.github.u2894638479.kotlinmcui.context.closeScreen
import io.github.u2894638479.kotlinmcui.utils.Simple

context(ctx: DslContext)
fun RingInfo.changer(modifier: Modifier = Modifier, constraint: RingInfo.Constraint, onChange: (RingInfo) -> Unit) = Row(modifier,id = this) {
    Simple.Button("code") {
        showScreen {
            ConfigTextConvertPage(this@changer) {
                it ?: return@ConfigTextConvertPage this@changer
                if(it in constraint) {
                    onChange(it)
                    closeScreen()
                    it
                } else {
                    closeScreen()
                    showScreen {
                        Column(Modifier.size(Measure.AUTO_MIN, Measure.AUTO_MIN)) {
                            TextFlatten { "pasted content not in constraint".emit() }
                            Spacer(Modifier.height(40.scaled)) {}
                            Row {
                                Simple.Button("auto adapt") {
                                    closeScreen()
                                    onChange(it.apply { coerceIn(constraint) })
                                }
                                Simple.Button("cancel") {
                                    closeScreen()
                                }
                            }
                        }
                        MyBackground()
                    }
                    this@changer
                }
            }
            MyBackground()
        }
    }
}

context(ctx: DslContext)
fun RingInfo.editor(
    modifier: Modifier = Modifier,
    constraint: RingInfo.Constraint,
    color: Color
): DslChild = Column(modifier, id = this) {
    Row {
        SliderConfig(constraint.radiusRange, ::radius)
        SliderConfig(constraint.widthRange, ::width)
    }
    Row {
        SliderConfig(-5.0..5.0, ::speed)
        SliderConfig(constraint.heightRange, ::height)
    }
    Row {
        BoolConfig(::autoSide)
        if(!autoSide) SliderConfig(3..100, ::sides)
    }
    Button(Modifier.padding(2.scaled)) {
        Column {
            TextFlatten(Modifier.padding(5.scaled)) { "${translate("bahalo.style")}: ${translate(style.textKey)}".emit() }
            style.editor(Modifier.padding(5.scaled))
        }.animateHeight().renderScissor()
    }.clickable { style = style.next }

    Button(Modifier.padding(2.scaled)) {
        Column(Modifier.padding(5.scaled)) {
            Column(Modifier.height(Measure.AUTO_MIN)) {
                Row(Modifier.width(Measure.AUTO_MIN)) {
                    TextFlatten { "${translate("bahalo.sampler")}:${translate(sampler.textKey)}".emit() }
                }
                sampler.editor(Modifier)
            }
        }.animateHeight().renderScissor()
    }.clickable(!constraint.fixSampler) {
        sampler = when(sampler) {
            is ColorSampler.Sample -> ColorSampler.Fixed()
            is ColorSampler.Fixed -> ColorSampler.Sample()
        }
    }

    if(constraint.maxSubRingNum > 0 || subRings.isNotEmpty()) {
        TextFlatten(Modifier.padding(5.scaled)) { translate("bahalo.ui.subrings").emit() }
        subRings.editor(Modifier, { translate("bahalo.ui.subring",subRings.indexOf(it)) },
            constraint.maxSubRingNum,{ SubRingInfo().apply {
            val constraint = subRingConstraint(constraint)
            ringInfo.radius = constraint.radiusRange.run { start + endInclusive } / 2
            ringInfo.height = 0.0
            ringInfo.width = constraint.widthRange.run { start + endInclusive } / 2
            ringInfo.sampler = ColorSampler.Sample()
        } },color) {
            SliderConfig(-5.0..5.0, it::revolutionSpeed)
            it.ringInfo.editor(Modifier.padding(5.scaled),subRingConstraint(constraint),color.changeHSV(h = color.hFloat + 1/6f))
        }
    }
    Spacer(Modifier.weight(Double.MAX_VALUE)) {}
}
