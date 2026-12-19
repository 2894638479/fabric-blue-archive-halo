package test.mixin;

import net.minecraft.class_3675;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Test clients only. Preserve game-side state, but never warp or confine the OS cursor. */
@Mixin(value = class_3675.class, remap = false, priority = 2000)
public abstract class NoCursorMixin {
    // InputUtil.setCursorParameters takes a handle on older versions and a Window on newer ones.
    @Inject(method = "method_15984", at = @At("HEAD"), cancellable = true, require = 1)
    private static void halotest$skipNativeCursor(CallbackInfo ci) {
        ci.cancel();
        System.out.println("HALOTEST CURSOR suppressed");
    }
}
