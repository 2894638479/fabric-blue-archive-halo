package io.github.u2894638479.bahalo.render

import io.github.u2894638479.bahalo.cache.BeaconCache
import io.github.u2894638479.bahalo.cache.BeaconCacheMap
import io.github.u2894638479.bahalo.cache.BeaconCacheMapMap
import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.config.ColorSampler
import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.math.Vec3L
import net.minecraft.block.entity.BeaconBlockEntity
import net.minecraft.client.render.VertexConsumerProvider
import net.minecraft.client.render.block.entity.BeaconBlockEntityRenderer
import net.minecraft.client.render.block.entity.BlockEntityRendererFactory
import net.minecraft.client.util.math.MatrixStack
import net.minecraft.util.math.Vec3d

// 1.20.1 supplies RGB floats; retain the old color constructor’s truncation and clamping.
private fun beamColor(rgb: FloatArray): HaloColor {
    fun channel(i: Int) = (rgb[i] * 255).toInt().coerceIn(0, 255)
    return HaloColor.ofARGB((0xff shl 24) or (channel(0) shl 16) or (channel(1) shl 8) or channel(2))
}

class BeaconHaloRenderer(ctx: BlockEntityRendererFactory.Context?) : BeaconBlockEntityRenderer(ctx) {
    override fun render(
        entity: BeaconBlockEntity, tickDelta: Float, matrices: MatrixStack,
        vertexConsumers: VertexConsumerProvider, light: Int, overlay: Int
    ) {
        if(!Config.instance.special.enableBeaconHalos) return super.render(entity, tickDelta, matrices, vertexConsumers, light, overlay)
        val segments = entity.beamSegments.ifEmpty { return }.map {
            ColorSampler.Segment(it.height, beamColor(it.color))
        }
        if(!shouldRender(entity,segments)) return
        context(RenderParam(vertexConsumers,matrices,entity.world?.time ?: return,tickDelta)) {
            render(entity,segments)
        }
        super.render(entity, tickDelta, matrices, vertexConsumers, light, overlay)
    }

    fun shouldRender(entity: BeaconBlockEntity,segments: List<ColorSampler.Segment>): Boolean {
        if (Config.instance.special.clientCache) {
            val cachePos = Vec3L(entity.pos)
            val map = BeaconCacheMap.current ?: return false
            val newCache = BeaconCache(segments, entity.level)
            if (map[cachePos] != newCache) {
                map[cachePos] = newCache
                BeaconCacheMapMap.save()
            }
            return false
        }
        return true
    }

    context(rp: RenderParam)
    fun render(entity: BeaconBlockEntity,segments:List<ColorSampler.Segment>) {
        stack {
            ms.translate(0.5, 0.0, 0.5)
            val infos = Config.instance.levels[entity.level]
            infos.forEach {
                renderRingInfo(it, segments)
            }
        }
    }

    override fun getRenderDistance() =  Int.MAX_VALUE
    override fun isInRenderDistance(beaconBlockEntity: BeaconBlockEntity?, vec3d: Vec3d?) =
        beaconBlockEntity?.isRemoved == false
}