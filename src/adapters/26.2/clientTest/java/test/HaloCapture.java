package test;

import com.mojang.blaze3d.pipeline.RenderTarget;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;

final class HaloCapture {
    static RenderTarget target(Minecraft client) {
        return client.gameRenderer.mainRenderTarget();
    }

    static Screen screen(Minecraft client) {
        return client.gui.screen();
    }

    static boolean loading(Minecraft client) {
        return client.gui.overlay() != null;
    }

    static void show(Minecraft client, Screen screen) {
        client.gui.setScreen(screen);
    }

    static boolean hudHidden(Minecraft client) {
        return client.gui.hud.isHidden();
    }
}
