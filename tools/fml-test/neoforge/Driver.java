package test;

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

    boolean openMenu(String id) {
        var mod = ModList.get().getModContainerById(id).orElseThrow();
        var factory = mod.getCustomExtension(IConfigScreenFactory.class);
        if (factory.isEmpty()) return false;
        var screen = factory.get().createScreen(mod, new TitleScreen());
        if (screen == null) throw new AssertionError("Empty config screen");
        setScreen(screen);
        return true;
    }
}
