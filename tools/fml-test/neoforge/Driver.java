package test;

import net.minecraft.client.CameraType;
import net.minecraft.client.gui.screens.TitleScreen;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.gui.IConfigScreenFactory;
import net.neoforged.neoforge.common.NeoForge;

@Mod("halotest")
public final class Driver extends View {
    public Driver() {
        NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post event) -> tick());
    }

    boolean inWorld() { return mc().player != null && mc().level != null; }
    void command(String text) { mc().getConnection().sendCommand(text); }
    void thirdPerson() {
        mc().options.setCameraType(CameraType.THIRD_PERSON_BACK);
        if (mc().options.getCameraType() != CameraType.THIRD_PERSON_BACK)
            throw new AssertionError("Camera switch failed");
    }
    boolean openMenu(String id) {
        var mod = ModList.get().getModContainerById(id).orElseThrow();
        var factory = mod.getCustomExtension(IConfigScreenFactory.class);
        if (factory.isEmpty()) return false;
        var screen = factory.get().createScreen(mod, new TitleScreen());
        if (screen == null) throw new AssertionError("Empty config screen");
        setScreen(screen);
        return true;
    }
    void closeMenu() { screen().onClose(); }
    void stop() { mc().stop(); }
}
