package test.mixin;

import io.github.u2894638479.bahalo.BufferedBeaconsKt;
import net.minecraft.client.renderer.LevelRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Count at the world boundary, not at the injection point being checked. */
@Mixin(value = LevelRenderer.class, remap = false)
public abstract class FrameMixin {
    @Inject(method = "renderLevel", at = @At("HEAD"), require = 1)
    private void halotest$begin(CallbackInfo ci) { BufferedBeaconsKt.beginFrame(); }

    @Inject(method = "renderLevel", at = @At("RETURN"), require = 1)
    private void halotest$end(CallbackInfo ci) { BufferedBeaconsKt.endFrame(); }
}
