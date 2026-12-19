package test.mixin;

import com.mojang.blaze3d.platform.InputConstants;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Test clients only. Preserve game-side state, but never warp or confine the OS cursor. */
@Mixin(value = InputConstants.class, remap = false, priority = 2000)
public abstract class NoCursorMixin {
    @Inject(method = "grabOrReleaseMouse", at = @At("HEAD"), cancellable = true, require = 1)
    private static void halotest$skipNativeCursor(CallbackInfo ci) {
        ci.cancel();
        System.out.println("HALOTEST CURSOR suppressed");
    }
}
