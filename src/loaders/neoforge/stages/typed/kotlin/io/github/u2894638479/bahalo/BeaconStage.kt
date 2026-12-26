package io.github.u2894638479.bahalo

import net.neoforged.neoforge.client.event.RenderLevelStageEvent
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS

internal fun registerBeaconStage() {
    EVENT_BUS.addListener { event: RenderLevelStageEvent.AfterEntities ->
        renderCachedBeacons(event.poseStack, event.camera, tickProgress(event.partialTick))
    }
}
