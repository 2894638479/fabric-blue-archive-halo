package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.config.Config;
import net.minecraft.client.render.fog.FogRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

@Mixin(FogRenderer.class)
public class BackgroundRendererMixin {
    // 1.21.11 dropped the boolean parameter. Slot 8 holds the converted block distance.
    @ModifyVariable(method = "applyFog(Lnet/minecraft/client/render/Camera;ILnet/minecraft/client/render/RenderTickCounter;FLnet/minecraft/client/world/ClientWorld;)Lorg/joml/Vector4f;",
            at = @At("STORE"), index = 8)
    private float bluearchivehalo$setFogDistance(float distance) {
        return distance + (float) Config.Companion.getInstance().getSpecial().getExtraFarPlane();
    }
}
