package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.RenderHooksKt;
import net.minecraft.block.entity.BeaconBlockEntity;
import net.minecraft.block.entity.BlockEntity;
import net.minecraft.client.render.WorldRenderer;
import net.minecraft.client.render.chunk.ChunkBuilder;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

import java.util.List;

@Mixin(value = WorldRenderer.class, priority = 10000)
public class WorldRendererMixin {
    @Redirect(method = RenderHooksKt.BLOCK_ENTITY_PASS, at = @At(value = "INVOKE",
            target = "Lnet/minecraft/client/render/chunk/ChunkBuilder$ChunkData;getBlockEntities()Ljava/util/List;"),
            require = 0)
    private List<BlockEntity> bluearchivehalo$skipDuplicateBeacons(ChunkBuilder.ChunkData chunk) {
        List<BlockEntity> entities = chunk.getBlockEntities();
        // Filter this pass only; never remove entries from the renderer's shared chunk data.
        for (BlockEntity entity : entities) {
            if (entity instanceof BeaconBlockEntity) {
                return entities.stream().filter(e -> !(e instanceof BeaconBlockEntity)).toList();
            }
        }
        return entities;
    }
}
