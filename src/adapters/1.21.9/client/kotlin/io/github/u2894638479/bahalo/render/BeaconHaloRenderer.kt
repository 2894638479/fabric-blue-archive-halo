package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.cache.BeaconCache
import io.github.u2894638479.bahalo.config.Config
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.client.render.block.entity.BeaconBlockEntityRenderer
import net.minecraft.client.render.block.entity.state.BeaconBlockEntityRenderState
import net.minecraft.client.render.command.ModelCommandRenderer
import net.minecraft.client.render.command.OrderedRenderCommandQueue
import net.minecraft.client.render.state.CameraRenderState
import net.minecraft.client.util.math.MatrixStack
import net.minecraft.util.math.Vec3d

class BeaconHaloRenderer : BeaconBlockEntityRenderer<BeaconBlockEntity>() {
    // Extract once per beacon. Do not retain the live block entity on the render queue.
    private class HaloState : BeaconBlockEntityRenderState() {
        var direct: BeaconCache? = null
        var drawVanilla = true
        var tick = 0L
        var partial = 0f
    }

    override fun createRenderState(): BeaconBlockEntityRenderState = HaloState()

    override fun updateRenderState(
        entity: BeaconBlockEntity, state: BeaconBlockEntityRenderState, tickDelta: Float,
        cameraPos: Vec3d, crumblingOverlay: ModelCommandRenderer.CrumblingOverlayCommand?
    ) {
        super.updateRenderState(entity, state, tickDelta, cameraPos, crumblingOverlay)
        if (state is HaloState) {
            val enabled = Config.instance.special.enableBeaconHalos
            state.direct = if (enabled) collectDirectBeacon(entity) else null
            state.drawVanilla = !enabled || state.direct != null
            state.tick = entity.world?.time ?: 0L
            state.partial = tickDelta
        }
    }

    override fun render(
        state: BeaconBlockEntityRenderState, matrices: MatrixStack,
        queue: OrderedRenderCommandQueue, camera: CameraRenderState
    ) {
        if (state is HaloState) {
            if (!state.drawVanilla) return
            state.direct?.let { beacon ->
                context(RenderParam(queue, matrices, state.tick, state.partial)) { renderDirectBeacon(beacon) }
            }
        }
        super.render(state, matrices, queue, camera)
    }

    override fun getRenderDistance() = Int.MAX_VALUE
    override fun isInRenderDistance(beaconBlockEntity: BeaconBlockEntity?, vec3d: Vec3d?) =
        beaconBlockEntity?.isRemoved == false
}

context(rp: RenderParam)
internal fun drawBeam(offset: Int, height: Int?, color: Int) {
    val rotation = Math.floorMod(tick, 40).toFloat() + tickDelta.toFloat()
    BeaconBlockEntityRenderer.renderBeam(ms, vc, 1f, rotation, offset, height ?: 2048, color)
}
