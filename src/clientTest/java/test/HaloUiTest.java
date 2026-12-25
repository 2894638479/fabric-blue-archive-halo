package test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;

/** Runs only in the normal client: GameTest removes the GLFW callbacks needed by KotlinMCUI. */
public final class HaloUiTest implements ClientModInitializer {
    private final String mode = System.getProperty("halo.ui");
    private enum Step { TITLE, OPEN, SNAPSHOT, CLOSED, STOP }
    private Step step = Step.TITLE;
    private static final Path CONFIG = Path.of("config/blue-archive-halo-config.json");
    private java.nio.file.attribute.FileTime beforeOpen;
    private int ticks, delay;
    private Screen page;
    private boolean originalHud;
    private final CompletableFuture<Void> capture = new CompletableFuture<>();

    @Override public void onInitializeClient() {
        if (mode == null) return;
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            try {
                tick(client);
            } catch (Throwable failure) {
                step = Step.STOP;
                System.out.println("HALOUI FAIL " + failure);
                failure.printStackTrace();
                client.stop();
            }
        });
    }

    private Screen configScreen() throws Exception {
        var loader = FabricLoader.getInstance();
        boolean full = mode.equals("full");
        if ((!full && !mode.equals("menu")) || loader.isDevelopmentEnvironment()
                || Boolean.getBoolean("fabric.client.gametest") || !loader.isModLoaded("modmenu")
                || !loader.isModLoaded("kotlinmcui") || !loader.isModLoaded("kotlinmcuibackend")
                || loader.isModLoaded("iris") || loader.isModLoaded("sodium"))
            throw new AssertionError("Wrong production UI environment");
        var paths = loader.getModContainer("blue-archive-halo").orElseThrow().getOrigin().getPaths();
        if (paths.size() != 1 || !Files.isSameFile(paths.getFirst(), Path.of(System.getProperty("halo.jar"))))
            throw new AssertionError("Wrong mod origin: " + paths);
        verifyCoreEntry();
        // Check what the menu actually advertises and opens, not just the result
        // of constructing a new factory after the game has already initialized.
        var menu = Class.forName("com.terraformersmc.modmenu.ModMenu");
        var id = "blue-archive-halo";
        boolean available = (boolean) menu.getMethod("hasConfigScreen", String.class).invoke(null, id);
        System.out.println("HALOUI AVAILABLE " + available);
        if (available != full) throw new AssertionError("Incorrect Mod Menu button state");
        var screen = (Screen) menu.getMethod("getConfigScreen", String.class, Screen.class)
                .invoke(null, id, null);
        if ((screen != null) != full) throw new AssertionError("Incorrect Mod Menu entry gate");
        System.out.println("HALOUI FACTORY " + screen);
        return screen;
    }

    // The newer Core discovers client entries independently from Mod Menu.
    private void verifyCoreEntry() throws Exception {
        var registry = Class.forName("io.github.u2894638479.kotlinmcui.entry.DslEntryLoader");
        var entries = (Iterable<?>) registry.getMethod("getEntries").invoke(registry.getField("INSTANCE").get(null));
        var gui = Class.forName("io.github.u2894638479.kotlinmcui.entry.DslEntryGui");
        int count = 0;
        for (var pair : entries) {
            var entry = pair.getClass().getMethod("getFirst").invoke(pair);
            if (entry.getClass().getName().equals("io.github.u2894638479.bahalo.GuiEntry") && gui.isInstance(entry))
                count++;
        }
        if (count != 1) throw new AssertionError("Expected one Halo Core GUI entry, got " + count);
        System.out.println("HALOUI REGISTRY GuiEntry count=" + count);
    }

    private void tick(Minecraft client) throws Exception {
        if (step == Step.STOP) return;
        if (++ticks > 2400) throw new AssertionError("Timed out waiting for " + step);
        if (delay-- > 0) return;
        switch (step) {
            case TITLE -> {
                if (!client.isGameLoadFinished() || HaloCapture.loading(client)
                        || !(HaloCapture.screen(client) instanceof TitleScreen)) return;
                originalHud = HaloCapture.hudHidden(client);
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                page = configScreen();
                if (page == null) {
                    finish(client);
                    return;
                }
                HaloCapture.show(client, page);
                delay = 35;
                step = Step.OPEN;
            }
            case OPEN -> {
                if (HaloCapture.screen(client) != page) throw new AssertionError("Config page not mounted");
                if (!Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                    throw new AssertionError("Config written while page open");
                if (!HaloCapture.hudHidden(client)) throw new AssertionError("HUD not hidden while page open");
                System.out.println("HALOUI OPEN hudHidden=true configUnchanged=true");
                var path = Path.of("screenshots", "ui.png");
                Files.createDirectories(path.getParent());
                Screenshot.takeScreenshot(HaloCapture.target(client), image -> {
                    try (image) {
                        image.writeToFile(path);
                        capture.complete(null);
                    } catch (Exception ex) {
                        capture.completeExceptionally(ex);
                    }
                });
                step = Step.SNAPSHOT;
            }
            case SNAPSHOT -> {
                if (!capture.isDone()) return;
                capture.join();
                page.onClose();
                delay = 15;
                step = Step.CLOSED;
            }
            case CLOSED -> {
                if (HaloCapture.screen(client) == page || HaloCapture.hudHidden(client) != originalHud)
                    throw new AssertionError("Page did not close or HUD not restored");
                if (Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                    throw new AssertionError("Config not saved on close");
                System.out.println("HALOUI CLOSED hudHidden=" + originalHud + " saved=true");
                finish(client);
            }
        }
    }

    private void finish(Minecraft client) {
        step = Step.STOP;
        System.out.println("HALOUI PASS " + mode);
        client.stop();
    }
}
