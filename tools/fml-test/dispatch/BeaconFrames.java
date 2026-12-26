package test;

import com.mojang.blaze3d.vertex.PoseStack;

/** Observe the world boundary independently from the production mixin or event being tested. */
public final class BeaconFrames {
    private static boolean rendering;
    private static int calls;
    private static int frames;

    public static void beginFrame() {
        if (rendering) throw new AssertionError("Nested world rendering");
        rendering = true;
        calls = 0;
    }

    public static void submit(PoseStack pose, Object input, float partialTick) {
        if (!rendering || ++calls != 1 || pose == null || input == null || !Float.isFinite(partialTick))
            throw new AssertionError("Invalid or duplicate beacon callback");
    }

    public static void endFrame() {
        if (!rendering || calls != 1) throw new AssertionError("Missing beacon callback");
        rendering = false;
        if (++frames == 16) System.out.println("FMLPROBE one beacon callback per frame");
    }
}
