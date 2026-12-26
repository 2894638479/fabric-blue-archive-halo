package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.BufferedBeaconsKt;
import net.minecraft.client.render.Camera;
import net.minecraft.client.render.Frustum;
import net.minecraft.client.render.VertexConsumerProvider;
import net.minecraft.client.render.WorldRenderer;
import net.minecraft.client.util.math.MatrixStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(WorldRenderer.class)
public abstract class BeaconPassMixin {
    // Forge adds a frustum and returns the outline flag. Submit once before the
    // section loop, even if the camera sees no loaded beacon or no sections.
    @Inject(method = "renderBlockEntities", at = @At("HEAD"), require = 1, allow = 1)
    private void bluearchivehalo$renderCached(MatrixStack stack, VertexConsumerProvider.Immediate main,
                                              VertexConsumerProvider.Immediate outline, Camera camera,
                                              float tick, Frustum frustum, CallbackInfoReturnable<Boolean> ci) {
        BufferedBeaconsKt.renderCachedBeacons(stack, camera, tick);
    }
}
