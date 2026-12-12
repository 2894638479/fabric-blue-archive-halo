package test;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.minecraft.client.gui.screens.TitleScreen;
import javax.imageio.ImageIO;
import java.io.IOException;
import java.nio.file.Path;
import org.lwjgl.glfw.GLFW;

public final class HaloTest implements FabricClientGameTest {
    @Override public void runTest(ClientGameTestContext c) {
        c.waitForScreen(TitleScreen.class);
        c.getInput().resizeWindow(960, 540);
        try (var world = c.worldBuilder().create()) {
            var server = world.getServer();
            server.runCommand("gamemode creative @a");
            server.runCommand("time set noon");
            server.runCommand("weather clear");
            server.runCommand("tp @a 0.5 211 25.5 180 14");
            server.runCommand("setblock 0 210 25 minecraft:glass");
            server.runCommand("fill -1 195 -1 1 195 1 minecraft:iron_block");
            server.runCommand("setblock 0 196 0 minecraft:beacon");
            server.runCommand("setblock 0 197 0 minecraft:cyan_stained_glass");
            world.getClientLevel().waitForChunksRender();
            c.waitTicks(140);
            verify(c.takeScreenshot("beacon"), false);
            c.getInput().pressKey(GLFW.GLFW_KEY_F5);
            c.waitTicks(15);
            verify(c.takeScreenshot("player"), true);
        }
        c.waitForScreen(TitleScreen.class);
        System.out.println("HALOTEST PASS");
    }

    // Check color coverage instead of exact pixels: the pulse rotates and antialiasing varies.
    private static void verify(Path screenshot, boolean thirdPerson) {
        try {
            var image = ImageIO.read(screenshot.toFile());
            int magenta = 0, yellow = 0;
            for (int y = 0; y < image.getHeight(); y++) {
                for (int x = 0; x < image.getWidth(); x++) {
                    int pixel = image.getRGB(x, y);
                    int r = (pixel >> 16) & 255, g = (pixel >> 8) & 255, b = pixel & 255;
                    if (r > 190 && b > 190 && g < 140) magenta++;
                    if (y < image.getHeight() / 2 && r > 200 && g > 200 && b < 90) yellow++;
                }
            }
            if (magenta < 300 || (thirdPerson ? yellow < 30 : yellow > 20)) {
                throw new AssertionError(screenshot + ": magenta=" + magenta + ", yellow=" + yellow);
            }
        } catch (IOException e) {
            throw new AssertionError("Cannot read " + screenshot, e);
        }
    }
}
