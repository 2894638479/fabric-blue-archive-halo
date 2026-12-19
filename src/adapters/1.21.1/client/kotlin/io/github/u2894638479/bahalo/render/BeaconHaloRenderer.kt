package io.github.u2894638479.bahalo.render

import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.client.render.VertexConsumerProvider
import net.minecraft.client.render.block.entity.BeaconBlockEntityRenderer
import net.minecraft.client.render.block.entity.BlockEntityRendererFactory
import net.minecraft.client.util.math.MatrixStack
import net.minecraft.util.math.Vec3d

class BeaconHaloRenderer(ctx: BlockEntityRendererFactory.Context) : BeaconBlockEntityRenderer(ctx) {
    override fun render(
        entity: BeaconBlockEntity, tickDelta: Float, matrices: MatrixStack,
        vertexConsumers: VertexConsumerProvider, light: Int, overlay: Int
    ) {
        if (renderBeaconHalo(entity, tickDelta, matrices, vertexConsumers)) {
            super.render(entity, tickDelta, matrices, vertexConsumers, light, overlay)
        }
    }

    override fun getRenderDistance() = Int.MAX_VALUE
    override fun isInRenderDistance(beaconBlockEntity: BeaconBlockEntity?, vec3d: Vec3d?) =
        beaconBlockEntity?.isRemoved == false
}

context(rp: RenderParam)
internal fun drawBeam(offset: Int, height: Int?, color: Int) {
    BeaconBlockEntityRenderer.renderBeam(ms, vc, tickDelta.toFloat(), tick, offset, height ?: 1024, color)
}
