package io.github.u2894638479.bahalo;

import java.util.Map;
import net.minecraft.client.renderer.rendertype.RenderSetup;

/** ABI of the pipeline callback. The test must not change a single vanilla texture. */
public final class Entry {
    public static final Entry INSTANCE = new Entry();
    private boolean seen;

    public void modifyRenderSetup(RenderSetup setup, Map<?, ?> textures) {
        if (setup == null || textures == null) throw new AssertionError("Uninitialized render setup");
        if (!seen) {
            seen = true;
            System.out.println("FMLPROBE render setup textures available");
        }
    }
}
