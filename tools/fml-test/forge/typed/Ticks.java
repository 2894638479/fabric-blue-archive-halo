package test;

import net.minecraftforge.event.TickEvent;

final class Ticks {
    static void register(Driver driver) {
        TickEvent.ClientTickEvent.Post.BUS.addListener(event -> driver.tick());
    }
}
