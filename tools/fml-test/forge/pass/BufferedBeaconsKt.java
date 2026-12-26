package io.github.u2894638479.bahalo;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.Camera;

/**
 * Test-only sink for the unmodified production BeaconPassMixin. No Kotlin,
 * GUI or renderer is bundled. This verifies dispatch, not the rendered pixels.
 */
public final class BufferedBeaconsKt {
    private static boolean rendering;
    private static int calls;
    private static int frames;

    public static void beginFrame() {
        if (rendering) throw new AssertionError("Nested world rendering");
        rendering = true;
        calls = 0;
    }

    public static void renderCachedBeacons(PoseStack pose, Camera camera, float partialTick) {
        if (!rendering || ++calls != 1 || pose == null || camera == null || !Float.isFinite(partialTick))
            throw new AssertionError("Invalid or duplicate beacon callback");
    }

    public static void endFrame() {
        if (!rendering || calls != 1) throw new AssertionError("Missing beacon callback");
        rendering = false;
        if (++frames == 16) System.out.println("FMLPROBE one beacon callback per frame");
    }
}
