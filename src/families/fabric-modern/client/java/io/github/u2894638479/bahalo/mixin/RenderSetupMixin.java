package io.github.u2894638479.bahalo.mixin;

import io.github.u2894638479.bahalo.Entry;
import net.minecraft.client.renderer.rendertype.RenderSetup;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.Map;

@Mixin(RenderSetup.class)
public abstract class RenderSetupMixin {
    // The stored textures are common to all 26.x loaders. The constructor is not:
    // Forge 26.1 adds a sampler map, and 26.2 drops the buffer size.
    @Shadow @Final Map<String, RenderSetup.TextureBinding> textures;

    @Inject(method = "<init>", at = @At("RETURN"), require = 1, allow = 1)
    private void bahalo$modifyRenderSetup(CallbackInfo ci) {
        Entry.INSTANCE.modifyRenderSetup((RenderSetup) (Object) this, textures);
    }
}
