package test;

import java.io.File;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraftforge.client.ConfigScreenHandler.ConfigScreenFactory;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.fml.ModList;
import net.minecraftforge.fml.common.Mod;

@Mod("halotest")
public final class Driver extends Probe {
    public Driver() {
        MinecraftForge.EVENT_BUS.addListener((TickEvent.ClientTickEvent event) -> {
            if (event.phase == TickEvent.Phase.END) tick();
        });
    }

    private Minecraft mc() { return Minecraft.m_91087_(); }
    boolean inWorld() { return mc().f_91074_ != null && mc().f_91073_ != null; }
    Object screen() { return mc().f_91080_; }
    boolean hudHidden() { return mc().f_91066_.f_92062_; }
    void command(String text) { mc().m_91403_().m_246623_(text); }
    void thirdPerson() { mc().f_91066_.m_92157_(CameraType.THIRD_PERSON_BACK); }
    void capture(String name) {
        Screenshot.m_92295_(new File("."), name, mc().m_91385_(),
                result -> System.out.println("FMLPROBE shot=" + name));
    }
    String title() { return mc().f_91080_.m_96636_().getString(); }
    boolean openMenu(String id) {
        var mod = ModList.get().getModContainerById(id).orElseThrow();
        var factory = mod.getCustomExtension(ConfigScreenFactory.class);
        if (factory.isEmpty()) return false;
        var screen = factory.get().screenFunction().apply(mc(), new TitleScreen());
        if (screen == null) throw new AssertionError("Empty config screen");
        mc().m_91152_(screen);
        return true;
    }
    void closeMenu() { mc().f_91080_.m_7379_(); }
    void stop() { mc().m_91395_(); }
}
