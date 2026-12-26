package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext
import net.minecraft.client.util.math.MatrixStack
import org.joml.Matrix4f
import net.minecraftforge.client.event.RenderLevelStageEvent
import net.minecraftforge.common.MinecraftForge.EVENT_BUS

// Older Forge supplies the active stack. 50/52 dispatch AFTER_ENTITIES with
// the view rotation in both matrix slots. Vanilla draws block entities
// with a fresh stack there; applying that rotation again would displace rings.
private fun beaconStack(stack: MatrixStack?) = stack
private fun beaconStack(@Suppress("UNUSED_PARAMETER") view: Matrix4f) = MatrixStack()

internal fun registerBeaconStage(context: FMLJavaModLoadingContext) {
    onRegisterRenderers(context) { event ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
    }
    EVENT_BUS.addListener { event: RenderLevelStageEvent ->
        if (event.stage == RenderLevelStageEvent.Stage.AFTER_ENTITIES) {
            renderCachedBeacons(beaconStack(event.poseStack), event.camera, event.partialTick)
        }
    }
}
