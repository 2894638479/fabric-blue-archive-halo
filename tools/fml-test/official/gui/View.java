package test;

import java.io.File;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.Screen;

abstract class View extends OfficialProbe {
    Screen screen() { return mc().gui.screen(); }
    void setScreen(Screen screen) { mc().gui.setScreen(screen); }
    String title() { return screen().getTitle().getString(); }
    boolean hudHidden() { return mc().gui.hud.isHidden(); }
    void refreshTerrain() { mc().levelExtractor.allChanged(); }
    void capture(String name) {
        Screenshot.grab(new File("."), name, mc().gameRenderer.mainRenderTarget(), 1,
                result -> System.out.println("FMLPROBE shot=" + name));
    }
}
