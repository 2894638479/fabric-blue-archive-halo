package io.github.u2894638479.bahalo.render;

import net.minecraft.client.renderer.blockentity.BeaconRenderer;
import net.minecraft.client.renderer.blockentity.BlockEntityRendererProvider;

/** Observe the production renderer registration without drawing a Halo ring. */
@SuppressWarnings("rawtypes")
public final class BeaconHaloRenderer extends BeaconRenderer {
    public BeaconHaloRenderer(BlockEntityRendererProvider.Context context) {
        super(context);
        System.out.println("FMLPROBE event beacon renderer constructed");
    }
}
