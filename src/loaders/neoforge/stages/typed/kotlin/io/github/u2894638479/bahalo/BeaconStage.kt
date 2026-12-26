package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.neoforged.bus.api.IEventBus
import net.neoforged.neoforge.client.event.EntityRenderersEvent
import net.neoforged.neoforge.client.event.RenderLevelStageEvent
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS

internal fun registerBeaconStage(modBus: IEventBus) {
    modBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
    }
    EVENT_BUS.addListener { event: RenderLevelStageEvent.AfterEntities ->
        renderCachedBeacons(event.poseStack, event.camera, tickProgress(event.partialTick))
    }
}
