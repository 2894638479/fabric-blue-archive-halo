package io.github.u2894638479.bahalo.render;

import com.mojang.blaze3d.vertex.PoseStack;
import net.minecraft.client.renderer.SubmitNodeCollector;

public record RenderParam(SubmitNodeCollector queue, PoseStack pose, long ticks, float partialTick) {}
