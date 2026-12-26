package test;

import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

/** Forge 49 Quick Play can start an integrated server before Forge completes
 * resource loading. Use the ordinary world-opening API after the title loads. */
@Mod.EventBusSubscriber(modid = "halotest", value = Dist.CLIENT)
public final class StartFromTitle {
    private static boolean started;

    @SubscribeEvent
    public static void onTick(TickEvent.ClientTickEvent.Post event) {
        Minecraft mc = Minecraft.m_91087_();
        if (started || !(mc.f_91080_ instanceof TitleScreen) || mc.m_91265_() != null) return;
        started = true;
        System.out.println("FMLPROBE loading fixture after title");
        mc.m_231466_().m_306404_("HaloTest", () -> {
            System.out.println("FMLPROBE FAIL opening world");
            mc.m_91395_();
        });
    }
}
