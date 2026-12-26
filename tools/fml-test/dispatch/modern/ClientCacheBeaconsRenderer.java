package io.github.u2894638479.bahalo.render;

/** Match the context-parameter method on the real 26.x cache renderer. */
public final class ClientCacheBeaconsRenderer {
    public static final ClientCacheBeaconsRenderer INSTANCE = new ClientCacheBeaconsRenderer();

    public void render(RenderParam param) {
        test.BeaconFrames.submit(param.pose(), param.queue(), param.partialTick());
    }
}
