package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.render.RenderParam;
import io.github.u2894638479.bahalo.PlayerYawKt;
import io.github.u2894638479.bahalo.render.RenderPlayerRingKt;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.network.AbstractClientPlayerEntity;
import net.minecraft.client.render.command.OrderedRenderCommandQueue;
import net.minecraft.client.render.state.CameraRenderState;
import net.minecraft.client.render.entity.LivingEntityRenderer;
import net.minecraft.client.render.entity.state.LivingEntityRenderState;
import net.minecraft.client.render.entity.state.PlayerEntityRenderState;
import net.minecraft.client.util.math.MatrixStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(LivingEntityRenderer.class)
public class PlayerEntityRendererMixin {
    // PlayerEntityRenderer inherits this method. The bridge taking EntityRenderState
    // also runs for players, so match only the typed overload.
    @Inject(method = "render(Lnet/minecraft/client/render/entity/state/LivingEntityRenderState;Lnet/minecraft/client/util/math/MatrixStack;Lnet/minecraft/client/render/command/OrderedRenderCommandQueue;Lnet/minecraft/client/render/state/CameraRenderState;)V",
            at = @At("RETURN"))
    private void bluearchivehalo$renderPlayerHalo(LivingEntityRenderState state, MatrixStack matrices,
                                                 OrderedRenderCommandQueue queue, CameraRenderState camera,
                                                 CallbackInfo ci) {
        if (!(state instanceof PlayerEntityRenderState player)) return;
        MinecraftClient client = MinecraftClient.getInstance();
        // Mannequins also use player states. Resolve real players by id, not their display label.
        if (client.world == null || !(client.world.getEntityById(player.id) instanceof AbstractClientPlayerEntity entity)) return;
        RenderPlayerRingKt.renderPlayerRing(
                new RenderParam(queue, matrices, client.world.getTime(), client.getRenderTickCounter().getTickProgress(false)),
                entity.getName().getString(), PlayerYawKt.playerYaw(player), player.pitch
        );
    }
}
