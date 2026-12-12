package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.Entry
import io.github.u2894638479.bahalo.math.HaloColor
import net.minecraft.client.renderer.rendertype.RenderTypes

context(rp: RenderParam)
fun renderRing(radius: Double, width: Double, sides: Int, columnSides: Int, colorBy0to1: (Double) -> HaloColor) {
    ringGeometry(radius, width, sides, columnSides, { colorBy0to1(it).argbInt }) { write ->
        vc.submitCustomGeometry(ms, RenderTypes.beaconBeam(Entry.texture, true)) { pose, buffer ->
            write { x, y, z, argb -> buffer.addVertex(pose, x, y, z).setColor(argb) }
        }
    }
}
