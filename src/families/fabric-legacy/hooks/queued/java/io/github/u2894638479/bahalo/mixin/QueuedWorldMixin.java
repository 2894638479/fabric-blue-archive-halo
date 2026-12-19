package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.render.ClientCacheBeaconsRenderer;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.render.WorldRenderer;
import net.minecraft.client.render.command.OrderedRenderCommandQueueImpl;
import net.minecraft.client.render.state.WorldRenderState;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.util.math.Vec3d;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(WorldRenderer.class)
public class QueuedWorldMixin {
    // Run once before dispatch, even when no live beacon is visible.
    @Inject(method = "renderBlockEntities", at = @At("TAIL"))
    private void bluearchivehalo$queueCachedBeacons(MatrixStack matrices, WorldRenderState state,
                                                   OrderedRenderCommandQueueImpl queue, CallbackInfo ci) {
        MinecraftClient client = MinecraftClient.getInstance();
        if (client.world == null) return;
        Vec3d camera = state.cameraRenderState.pos;
        matrices.push();
        try {
            matrices.translate(-camera.x, -camera.y, -camera.z);
            ClientCacheBeaconsRenderer.INSTANCE.render(client.world.getTime(),
                    client.getRenderTickCounter().getTickProgress(false), matrices, queue);
        } finally {
            matrices.pop();
        }
    }
}
