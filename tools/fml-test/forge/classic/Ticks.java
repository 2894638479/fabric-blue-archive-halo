package test;

import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.TickEvent;

final class Ticks {
    static void register(Driver driver) {
        MinecraftForge.EVENT_BUS.addListener((TickEvent.ClientTickEvent event) -> {
            if (event.phase == TickEvent.Phase.END) driver.tick();
        });
    }
}
