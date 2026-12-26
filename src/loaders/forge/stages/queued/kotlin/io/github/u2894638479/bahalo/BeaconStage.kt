package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

// QueuedWorldMixin submits the cache. Never register a second pass on the event bus.
internal fun registerBeaconStage(context: FMLJavaModLoadingContext) {
    onRegisterRenderers(context) { event ->
        event.registerBlockEntityRenderer(BlockEntityType.BEACON) { BeaconHaloRenderer() }
    }
}
