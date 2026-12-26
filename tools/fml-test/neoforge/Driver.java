package test;

import java.io.File;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.TitleScreen;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.gui.IConfigScreenFactory;
import net.neoforged.neoforge.common.NeoForge;

@Mod("halotest")
public final class Driver extends Probe {
    public Driver() {
        NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post event) -> tick());
    }

    private Minecraft mc() { return Minecraft.getInstance(); }
    boolean inWorld() { return mc().player != null && mc().level != null; }
    Object screen() { return mc().screen; }
    boolean hudHidden() { return mc().options.hideGui; }
    void command(String text) { mc().getConnection().sendCommand(text); }
    void thirdPerson() { mc().options.setCameraType(CameraType.THIRD_PERSON_BACK); }
    void capture(String name) {
        Screenshot.grab(new File("."), name, mc().getMainRenderTarget(),
                result -> System.out.println("FMLPROBE shot=" + name));
    }
    String title() { return mc().screen.getTitle().getString(); }
    boolean openMenu(String id) {
        var mod = ModList.get().getModContainerById(id).orElseThrow();
        var factory = mod.getCustomExtension(IConfigScreenFactory.class);
        if (factory.isEmpty()) return false;
        var screen = factory.get().createScreen(mod, new TitleScreen());
        if (screen == null) throw new AssertionError("Empty config screen");
        mc().setScreen(screen);
        return true;
    }
    void closeMenu() { mc().screen.onClose(); }
    void stop() { mc().stop(); }
}
