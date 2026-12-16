package io.github.u2894638479.bahalo.ui

import io.github.u2894638479.kotlinmcui.component.DslComponent
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.context.scaled
import io.github.u2894638479.kotlinmcui.dsl.decorator.animateHeight
import io.github.u2894638479.kotlinmcui.dsl.decorator.background
import io.github.u2894638479.kotlinmcui.dsl.decorator.clickable
import io.github.u2894638479.kotlinmcui.dsl.decorator.highlightBox
import io.github.u2894638479.kotlinmcui.dsl.decorator.renderScissor
import io.github.u2894638479.kotlinmcui.dsl.forEachWithId
import io.github.u2894638479.kotlinmcui.dsl.local
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.Box
import io.github.u2894638479.kotlinmcui.dsl.ui.Button
import io.github.u2894638479.kotlinmcui.dsl.ui.Column
import io.github.u2894638479.kotlinmcui.dsl.ui.Row
import io.github.u2894638479.kotlinmcui.dsl.ui.Spacer
import io.github.u2894638479.kotlinmcui.dsl.ui.TextFlatten
import io.github.u2894638479.kotlinmcui.math.Color
import io.github.u2894638479.kotlinmcui.math.Measure
import io.github.u2894638479.kotlinmcui.math.px
import io.github.u2894638479.kotlinmcui.math.rect.height
import io.github.u2894638479.kotlinmcui.modifier.Modifier
import io.github.u2894638479.kotlinmcui.modifier.height
import io.github.u2894638479.kotlinmcui.modifier.padding
import io.github.u2894638479.kotlinmcui.modifier.weight
import io.github.u2894638479.kotlinmcui.modifier.width
import io.github.u2894638479.kotlinmcui.prop.getValue
import io.github.u2894638479.kotlinmcui.prop.setValue

context(ctx: DslContext)
fun <T> MutableCollection<T>.editor(
    modifier: Modifier = Modifier,
    text: (T) -> String,
    maxSize: Int,
    create:() -> T,
    color: Color,
    id: Any? = null,
    onRemove: ((T) -> Unit)? = null,
    removeKey: (T) -> String = { "bahalo.ui.remove" },
    unfolded: context(DslContext) (T)-> Unit
) = Column(modifier,id = id ?: unfolded::class) {
    val visible by local { this@editor.toMutableList() }

    // Player names are a set and can number in the thousands. Avoid a linear scan per row.
    val refresh = if (this@editor is Set<*>) size != visible.size || !containsAll(visible)
                  else !visible.containsAll(this)
    if (refresh) {
        visible.clear()
        visible.addAll(this)
    }
    var unfold by local<T?> { null }

    visible.forEachWithId {
        Column {
            if(it !in this) return@Column
            Column(Modifier.padding(1.scaled).height(Measure.AUTO_MIN)) {
                Row(Modifier.height(Measure.AUTO_MIN)) {
                    TextFlatten { text(it).emit() }
                    Button(Modifier.height(20.scaled).width(Measure.AUTO_MIN).padding(5.scaled)) {
                        TextFlatten(Modifier.padding(h = 5.scaled)) { translate(removeKey(it)).emit() }
                    }.clickable {
                        if (onRemove != null) {
                            onRemove(it)
                            if (unfold === it) unfold = null
                        } else remove(it)
                    }
                }
                if(unfold === it) unfolded(it)
            }.renderScissor().clickable {
                unfold = if(unfold === it) null else it
            }.highlightBox().background(color)
        }.animateHeight().renderScissor().change { delegate ->
            object : DslComponent by delegate {
                override fun layoutVertical() {
                    delegate.layoutVertical()
                    if(delegate.rect.height == 0.px) visible.remove(it)
                }
            }
        }
    }

    Box {
        if(size+1 <= maxSize) Button(Modifier.height(20.scaled).padding(5.scaled)) {
            TextFlatten { translate("bahalo.ui.add").emit() }
        }.clickable {
            if(size+1 <= maxSize) {
                val element = create()
                add(element)
                visible += element
            }
        }
    }.animateHeight()

    Spacer(Modifier.weight(Double.MAX_VALUE), Unit)
}
