package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.neoforged.bus.api.IEventBus
import net.neoforged.neoforge.client.event.EntityRenderersEvent
import net.neoforged.neoforge.client.event.RenderLevelStageEvent
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS

// 1.20.6 supplies the partial tick directly; newer versions pass RenderTickCounter.
private fun tickProgress(value: Float): Float = value

internal fun registerBeaconStage(modBus: IEventBus) {
    modBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
    }
    EVENT_BUS.addListener { event: RenderLevelStageEvent ->
        if (event.stage == RenderLevelStageEvent.Stage.AFTER_ENTITIES) {
            renderCachedBeacons(event.poseStack, event.camera, tickProgress(event.partialTick))
        }
    }
}
