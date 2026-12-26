package test;

import net.minecraft.client.gui.screens.TitleScreen;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.client.ConfigScreenHandler.ConfigScreenFactory;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.TickEvent;

@Mod("halotest")
public final class Driver extends View {
    public Driver() {
        NeoForge.EVENT_BUS.addListener((TickEvent.ClientTickEvent event) -> {
            if (event.phase == TickEvent.Phase.END) tick();
        });
    }

    boolean openMenu(String id) {
        var mod = ModList.get().getModContainerById(id).orElseThrow();
        var factory = mod.getCustomExtension(ConfigScreenFactory.class);
        if (factory.isEmpty()) return false;
        var screen = factory.get().screenFunction().apply(mc(), new TitleScreen());
        if (screen == null) throw new AssertionError("Empty config screen");
        setScreen(screen);
        return true;
    }
}
