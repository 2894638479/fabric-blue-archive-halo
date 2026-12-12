package test;

import com.mojang.blaze3d.pipeline.RenderTarget;
import net.minecraft.client.Minecraft;

final class HaloCapture {
    static RenderTarget target(Minecraft client) {
        return client.gameRenderer.mainRenderTarget();
    }
}
