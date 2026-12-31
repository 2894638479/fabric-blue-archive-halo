package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.ui.MyBackground
import io.github.u2894638479.kotlinmcui.context.DslContext
import io.github.u2894638479.kotlinmcui.context.closeScreen
import io.github.u2894638479.kotlinmcui.context.scaled
import io.github.u2894638479.kotlinmcui.dsl.forEachWithId
import io.github.u2894638479.kotlinmcui.dsl.local
import io.github.u2894638479.kotlinmcui.dsl.showScreen
import io.github.u2894638479.kotlinmcui.dsl.translate
import io.github.u2894638479.kotlinmcui.dsl.ui.*
import io.github.u2894638479.kotlinmcui.math.Color
import io.github.u2894638479.kotlinmcui.math.Measure
import io.github.u2894638479.kotlinmcui.scroll.Scroller
import io.github.u2894638479.kotlinmcui.modifier.Modifier
import io.github.u2894638479.kotlinmcui.modifier.height
import io.github.u2894638479.kotlinmcui.modifier.width
import io.github.u2894638479.kotlinmcui.modifier.padding
import io.github.u2894638479.kotlinmcui.widget.Presets
import io.github.u2894638479.kotlinmcui.dsl.root
import java.math.MathContext

context(ctx: DslContext)
internal fun shareButton(
    title: String,
    list: MutableList<RingInfo>,
    selected: RingInfo?,
    limit: Int,
    constraint: RingInfo.Constraint,
    onApplied: () -> Unit = {},
    current: () -> List<RingInfo>?
) = Presets.Button(translate(if (selected == null) "bahalo.share.group" else "bahalo.share.single")) {
    val session = RingShare(list, selected, limit, constraint, current)
    showScreen(title) {
        SharePage(title, session, onApplied)
        MyBackground()
    }
}

private fun Double.display() = toBigDecimal().round(MathContext(6)).stripTrailingZeros().toPlainString()

context(ctx: DslContext)
private fun SharePage(title: String, session: RingShare, onApplied: () -> Unit) = Column(Modifier.padding(12.scaled)) {
    // Capture the screen context, not clipboard contents. Read only on an explicit paste.
    val readClipboard = { root.rootUtils.clipboard }
    val writeClipboard = { code: String -> root.rootUtils.clipboard = code }
    val pending = session.preview
    TextAutoFold(Modifier.height(Measure.AUTO_MIN).padding(4.scaled)) { title.emit() }
    // Keep paste in the middle: a double click must never land on the newly shown confirm action.
    Row(Modifier.height(24.scaled)) {
        if (pending == null) {
            Presets.Button(translate("bahalo.share.copy"), active = session.count > 0) {
                session.copy(writeClipboard)
            }
        } else {
            Presets.Button(translate("bahalo.share.confirm")) {
                if (session.confirm()) {
                    onApplied()
                    closeScreen()
                }
            }
        }
        Presets.Button(translate("bahalo.share.paste")) {
            session.paste(readClipboard)
        }
        Presets.Button(translate("bahalo.share.cancel")) { closeScreen() }
    }
    Row {
        val scroller = local { Scroller.empty }
        ScrollableColumn(Modifier.padding(4.scaled), scroller, id = pending ?: session) {
            session.message?.let { msg ->
                TextAutoFold(Modifier.padding(4.scaled)) {
                    translate("bahalo.share." + msg.key, *msg.args).emit(if (msg.key == "copied") Color.GREEN else Color.RED)
                }
            }
            if (pending == null) {
                TextAutoFold(Modifier.padding(4.scaled)) {
                    translate(if (session.group) "bahalo.share.groupHint" else "bahalo.share.singleHint", session.count).emit()
                }
                return@ScrollableColumn
            }
            TextAutoFold(Modifier.padding(4.scaled)) {
                translate("bahalo.share.replace", session.count, pending.rings.size).emit()
            }
            TextAutoFold(Modifier.padding(4.scaled)) {
                val source = translate(if (pending.source.player) "bahalo.page.playerRings" else "bahalo.page.beaconRings")
                val scope = translate(if (pending.source.group) "bahalo.share.group" else "bahalo.share.single")
                translate("bahalo.share.source", source, scope).emit()
            }
            if (pending.scale != 1.0) {
                TextAutoFold(Modifier.padding(4.scaled)) {
                    translate("bahalo.share.scale", pending.scale.display()).emit()
                }
            }
            if (pending.skippedFields > 0) {
                TextAutoFold(Modifier.padding(4.scaled)) {
                    translate("bahalo.share.skipped", pending.skippedFields).emit()
                }
            }
            pending.rings.withIndex().forEachWithId { (i, ring) ->
                val color = when (val sampler = ring.sampler) {
                    is ColorSampler.Fixed -> "#%08X".format(sampler.color.rgbaInt)
                    is ColorSampler.Sample -> translate(sampler.textKey) + " " + sampler.height
                }
                TextAutoFold(Modifier.padding(2.scaled)) {
                    translate("bahalo.share.summary", i + 1, translate(ring.style.textKey),
                        ring.radius.display(), ring.width.display(), ring.height.display(),
                        color, ring.subRings.size).emit()
                }
            }
            if (pending.changes.isNotEmpty() || pending.fixedColors.isNotEmpty()) {
                TextAutoFold(Modifier.padding(2.scaled)) { translate("bahalo.share.adjust").emit() }
                pending.fixedColors.forEachWithId { path ->
                    TextAutoFold { translate("bahalo.share.fixed", path).emit() }
                }
                pending.changes.forEachWithId { change ->
                    TextAutoFold {
                        translate("bahalo.share.change", change.path, translate("bahalo.conf." + change.field),
                            change.before.display(), change.after.display()).emit()
                    }
                }
            }
        }
        ScrollBarVertical(Modifier.width(8.scaled), scroller, id = pending ?: session)
    }
}
