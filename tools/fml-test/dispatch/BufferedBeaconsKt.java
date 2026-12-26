package io.github.u2894638479.bahalo;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.Camera;

/**
 * Sink for the unmodified BeaconPassMixin or event subscription. We check
 * dispatch without loading Halo UI or drawing Halo geometry.
 */
public final class BufferedBeaconsKt {
    public static void renderCachedBeacons(PoseStack pose, Camera camera, float partialTick) {
        test.BeaconFrames.submit(pose, camera, partialTick);
    }
}
