package test;

import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraftforge.client.ConfigScreenHandler.ConfigScreenFactory;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.fml.ModList;
import net.minecraftforge.fml.common.Mod;

@Mod("halotest")
public final class Driver extends View {
    public Driver() {
        MinecraftForge.EVENT_BUS.addListener((TickEvent.ClientTickEvent event) -> {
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
