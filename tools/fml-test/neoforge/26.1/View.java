package test;

import java.io.File;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.Screen;

abstract class View extends Probe {
    Minecraft mc() { return Minecraft.getInstance(); }
    Screen screen() { return mc().screen; }
    void setScreen(Screen screen) { mc().setScreen(screen); }
    String title() { return screen().getTitle().getString(); }
    boolean hudHidden() { return mc().options.hideGui; }
    void capture(String name) {
        Screenshot.grab(new File("."), name, mc().getMainRenderTarget(), 1,
                result -> System.out.println("FMLPROBE shot=" + name));
    }
}
