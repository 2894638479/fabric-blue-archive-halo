package io.github.u2894638479.bahalo.render;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.renderer.SubmitNodeCollector;

/** Match the production Kotlin object ABI without loading any Kotlin classes. */
public final class ClientCacheBeaconsRenderer {
    public static final ClientCacheBeaconsRenderer INSTANCE = new ClientCacheBeaconsRenderer();

    private ClientCacheBeaconsRenderer() {
        test.FilterCheck.verify();
    }

    public void render(long ticks, float partialTick, PoseStack pose, SubmitNodeCollector queue) {
        test.BeaconFrames.submit(pose, queue, partialTick);
    }
}
