package io.github.u2894638479.bahalo.mixin;

import com.llamalad7.mixinextras.injector.ModifyExpressionValue;
import io.github.u2894638479.bahalo.ChunkPassKt;
import io.github.u2894638479.bahalo.RenderHooksKt;
import net.minecraft.block.entity.BeaconBlockEntity;
import net.minecraft.block.entity.BlockEntity;
import net.minecraft.client.render.WorldRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

import java.util.List;

@Mixin(value = WorldRenderer.class, priority = 10000)
public class WorldRendererMixin {
    @ModifyExpressionValue(method = RenderHooksKt.BLOCK_ENTITY_PASS, at = @At(value = "INVOKE",
            target = ChunkPassKt.CHUNK_BLOCK_ENTITIES), require = 0)
    private List<BlockEntity> bluearchivehalo$skipDuplicateBeacons(List<BlockEntity> entities) {
        // Filter this pass only; never remove entries from the renderer's shared chunk data.
        for (BlockEntity entity : entities) {
            if (entity instanceof BeaconBlockEntity) {
                return entities.stream().filter(e -> !(e instanceof BeaconBlockEntity)).toList();
            }
        }
        return entities;
    }
}
