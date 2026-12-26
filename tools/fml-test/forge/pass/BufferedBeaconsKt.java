package io.github.u2894638479.bahalo;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.Camera;

/**
 * Test-only sink for the unmodified production BeaconPassMixin. No Kotlin,
 * GUI or renderer is bundled. This verifies dispatch, not the rendered pixels.
 */
public final class BufferedBeaconsKt {
    public static void renderCachedBeacons(PoseStack pose, Camera camera, float partialTick) {
        test.BeaconFrames.submit(pose, camera, partialTick);
    }
}
