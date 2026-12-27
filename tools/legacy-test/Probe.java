package test;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;
import javax.imageio.ImageIO;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.class_276;
import net.minecraft.class_310;
import net.minecraft.class_318;
import net.minecraft.class_437;
import net.minecraft.class_2246;
import net.minecraft.class_2338;
import net.minecraft.class_2580;
import net.minecraft.class_5498;

/** Isolated test mod using shared intermediary names; not shipped in Halo. */
public final class Probe implements ClientModInitializer {
    private static final String PACKAGE = "io.github.u2894638479.bahalo.";
    private static final Path SHOTS = Path.of("screenshots");
    private static final List<String> COMMANDS = List.of(
            "gamemode creative @s", "time set noon", "weather clear", "tp @s 0.5 211 25.5 180 14",
            "setblock 0 210 25 glass", "fill -1 195 -1 1 195 1 iron_block",
            "setblock 0 196 0 beacon", "setblock 0 197 0 cyan_stained_glass");
    private final String mode = System.getProperty("halo.ui");
    private final String graphics = System.getProperty("halo.graphics", "none");
    private static final Path CONFIG = Path.of("config/blue-archive-halo-config.json");
    private java.nio.file.attribute.FileTime beforeOpen;
    private static final class_2338 FLOOR = new class_2338(0, 210, 25);
    private static final class_2338 FILTER = new class_2338(0, 197, 0);
    private static final class_2338 BEACON_POS = new class_2338(0, 196, 0);
    private static final class_2338 WALL_POS = new class_2338(8, 212, 17);
    private int ticks, delay, readyTicks;
    private String waitingFor;
    private boolean originalHudHidden, terrainRebuilt;
    private enum Step { WORLD, BEACON, TURN, PLAYER, WALL, BACKDROP, CONTROL, MENU, PAGE, CLOSE, VERIFY, STOP }
    private Step step = Step.WORLD;

    private void shot(class_310 client, String name) throws ReflectiveOperationException {
        // The named screenshot overload gained a scale argument. Use Minecraft's
        // default scale of 1 and keep the same filenames across both signatures.
        verifyGraphics(name);
        Consumer<Object> done = result -> System.out.println("HALOPROBE SHOT " + name);
        try {
            class_318.class.getMethod("method_22690", File.class, String.class, class_276.class, int.class, Consumer.class)
                    .invoke(null, new File("."), name + ".png", client.method_1522(), 1, done);
        } catch (NoSuchMethodException oldSignature) {
            class_318.class.getMethod("method_22690", File.class, String.class, class_276.class, Consumer.class)
                    .invoke(null, new File("."), name + ".png", client.method_1522(), done);
        }
    }

    // Iris is present only in the two graphics profiles. Query it at capture, not
    // on startup: a shader can fail to compile or fall back during world reload.
    private void verifyGraphics(String shot) throws ReflectiveOperationException {
        if (graphics.equals("none")) return;
        var api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
        var instance = api.getMethod("getInstance").invoke(null);
        boolean active = (boolean) api.getMethod("isShaderPackInUse").invoke(instance);
        if (active != graphics.equals("shader")) throw new AssertionError("Unexpected shader state: " + active);
        System.out.println("HALOPROBE GRAPHICS " + shot + " shaders=" + active);
    }

    private void verifyMods() throws Exception {
        var loader = FabricLoader.getInstance();
        if (loader.isDevelopmentEnvironment() || loader.isModLoaded("modmenu") == mode.equals("bare")
                || !loader.isModLoaded("kotlinmcui") || !loader.isModLoaded("kotlinmcuibackend"))
            throw new AssertionError("Wrong UI dependencies");
        boolean iris = !graphics.equals("none");
        if (loader.isModLoaded("iris") != iris || loader.isModLoaded("sodium") != iris)
            throw new AssertionError("Wrong Iris/Sodium combination");
        var paths = loader.getModContainer("blue-archive-halo").orElseThrow().getOrigin().getPaths();
        if (paths.size() != 1 || !Files.isSameFile(paths.get(0), Path.of(System.getProperty("halo.jar"))))
            throw new AssertionError("Unexpected mod origin " + paths);
        verifyRegistry();
    }

    // Opening a screen from Mod Menu alone cannot prove Core discovered the new client registry.
    private void verifyRegistry() throws Exception {
        var registry = Class.forName("io.github.u2894638479.kotlinmcui.entry.DslEntryLoader");
        var entries = (Iterable<?>) registry.getMethod("getEntries").invoke(registry.getField("INSTANCE").get(null));
        int count = 0;
        for (var pair : entries) {
            var entry = pair.getClass().getMethod("getFirst").invoke(pair);
            if (entry.getClass().getName().equals(PACKAGE + "GuiEntry")) count++;
        }
        if (count != 1) throw new AssertionError("Expected one Halo registry entry, got " + count);
        System.out.println("HALOPROBE REGISTRY GuiEntry count=" + count);
    }

    private class_437 openConfig() throws Exception {
        // Exercise the registered factory, including Mod Menu's delayed providers.
        var menu = Class.forName("com.terraformersmc.modmenu.ModMenu");
        var id = "blue-archive-halo";
        var version = FabricLoader.getInstance().getModContainer("modmenu").orElseThrow().getMetadata().getVersion();
        if (version instanceof net.fabricmc.loader.api.SemanticVersion sem && sem.getVersionComponent(0) >= 16) {
            boolean available = (boolean) menu.getMethod("hasConfigScreen", String.class).invoke(null, id);
            System.out.println("HALOPROBE AVAILABLE " + available);
            if (available != mode.equals("full")) throw new AssertionError("Incorrect Mod Menu button state");
        }
        var screen = (class_437) menu.getMethod("getConfigScreen", String.class, class_437.class)
                .invoke(null, id, null);
        System.out.println("HALOPROBE FACTORY screen=" + screen);
        if ((screen != null) != mode.equals("full")) throw new AssertionError("Bad config gate");
        return screen;
    }

    // Wait on vanilla scene state, never on the resulting halo pixels. Chunk uploads
    // can still be pending after the integrated server acknowledges all setblocks.
    private String pendingScene(class_310 client) {
        if (client.field_1687 == null || !(client.field_1687.method_8321(BEACON_POS) instanceof class_2580 beacon))
            return "beacon block entity";
        if (beacon.method_10937().isEmpty()) return "active beacon beam";
        var world = client.field_1687;
        if (!world.method_8320(FLOOR).method_27852(class_2246.field_10033)) return "camera floor";
        if (!world.method_8320(FILTER).method_27852(class_2246.field_10248)) return "cyan filter";
        for (int x = -1; x <= 1; x++)
            for (int z = -1; z <= 1; z++)
                if (!world.method_8320(new class_2338(x, 195, z)).method_27852(class_2246.field_10085))
                    return "iron base";
        // Old culled sections can keep the upload queue busy until reload().
        // Only the rebuilt scene needs to finish meshing and uploading.
        if (terrainRebuilt && !client.field_1769.method_40050(BEACON_POS)) return "beacon chunk";
        if (terrainRebuilt && !client.field_1769.method_3281()) return "terrain uploads";
        return null;
    }

    private void tick(class_310 client) throws Exception {
        if (step == Step.STOP) return;
        if (++ticks > 2400) throw new AssertionError("Timeout waiting for " + step + ": " + waitingFor);
        if (delay > 0) { delay--; return; }
        switch (step) {
            case WORLD -> {
                if (client.field_1724 == null || client.field_1687 == null
                        || client.field_1755 != null || client.method_18506() != null) return;
                verifyMods();
                for (String command : COMMANDS) client.method_1562().method_45730(command);
                delay = 155; step = Step.BEACON;
            }
            case BEACON -> {
                String pending = pendingScene(client);
                if (pending != null) {
                    readyTicks = 0;
                    if (!pending.equals(waitingFor)) System.out.println("HALOPROBE WAIT " + pending);
                    waitingFor = pending;
                    return;
                }
                waitingFor = null;
                if (++readyTicks < 3) return;
                // Commands can reach an initially empty section before its first mesh is
                // ready. Rebuild once from the completed world, never in response to pixels.
                if (!terrainRebuilt) {
                    terrainRebuilt = true;
                    readyTicks = 0;
                    // Clear setup command feedback before the settling delay. Its overlay
                    // tints the iron platform on fast runs. Keep HUD visibility unchanged.
                    client.field_1705.method_1743().method_1808(false); // ChatHud.clear(false)
                    client.field_1769.method_3279(); // WorldRenderer.reload()
                    System.out.println("HALOPROBE TERRAIN REBUILD");
                    delay = 40;
                    return;
                }
                System.out.println("HALOPROBE SCENE READY tick=" + ticks);
                shot(client, "0000_beacon");
                delay = 10; step = Step.TURN;
            }
            case TURN -> {
                client.field_1690.method_31043(class_5498.field_26665); // third person, back
                delay = 22; step = Step.PLAYER;
            }
            case PLAYER -> {
                shot(client, "0001_player");
                delay = 18; step = graphics.equals("shader") ? Step.WALL : Step.MENU;
            }
            case WALL -> {
                // Move the player and camera together after both primary shots. Keep
                // angle, height and shader unchanged. A wall straddling x=0 could
                // render only one half with Sodium even after both chunks loaded.
                client.method_1562().method_45730("setblock 8 210 25 glass");
                client.method_1562().method_45730("fill 5 209 17 11 214 17 gray_concrete");
                client.method_1562().method_45730("tp @s 8.5 211 25.5 180 14");
                delay = 30; step = Step.BACKDROP;
            }
            case BACKDROP -> {
                if (!client.field_1687.method_8320(WALL_POS).method_27852(class_2246.field_10038)) return;
                client.field_1705.method_1743().method_1808(false);
                client.field_1769.method_3279();
                delay = 40; step = Step.CONTROL;
            }
            case CONTROL -> {
                if (!client.field_1769.method_40050(WALL_POS) || !client.field_1769.method_3281()) return;
                shot(client, "0002_backdrop");
                delay = 18; step = Step.MENU;
            }
            case MENU -> {
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                var screen = mode.equals("bare") ? null : openConfig();
                if (screen == null) step = Step.VERIFY;
                else {
                    originalHudHidden = client.field_1690.field_1842;
                    client.method_1507(screen);
                    delay = 35; step = Step.PAGE;
                }
            }
            case PAGE -> {
                if (client.field_1755 == null) throw new AssertionError("Screen closed unexpectedly");
                if (!Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                    throw new AssertionError("Config written while page open");
                if (!client.field_1690.field_1842)
                    throw new AssertionError("Config page did not hide HUD");
                System.out.println("HALOPROBE OPEN hudHidden=true configUnchanged=true");
                shot(client, "ui");
                delay = 20; step = Step.CLOSE;
            }
            case CLOSE -> {
                if (!Files.exists(SHOTS.resolve("ui.png"))) return;
                // Screen.close(), as on Escape. Replacing the screen only unmounts it temporarily.
                client.field_1755.method_25419();
                delay = 10; step = Step.VERIFY;
            }
            case VERIFY -> {
                if (mode.equals("full")) {
                    if (client.field_1755 != null) throw new AssertionError("Config did not close");
                    if (client.field_1690.field_1842 != originalHudHidden)
                        throw new AssertionError("HUD not restored after closing config");
                    if (Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                        throw new AssertionError("Config not saved on close");
                    System.out.println("HALOPROBE CLOSED hudHidden=" + client.field_1690.field_1842 + " saved=true");
                }
                var beacon = ImageIO.read(SHOTS.resolve("0000_beacon.png").toFile());
                boolean shader = graphics.equals("shader");
                if (!shader && !HaloPixels.checkLegacyScene(beacon, graphics.equals("iris-off")))
                    throw new AssertionError("Incomplete beacon base, beam or inner ring");
                boolean visible = HaloPixels.check(beacon, ImageIO.read(SHOTS.resolve("0001_player.png").toFile()), shader);
                if (shader) {
                    var control = HaloPixels.count(ImageIO.read(SHOTS.resolve("0002_backdrop.png").toFile()));
                    System.out.printf("HALOPROBE BACKDROP head=%d/%d%n", control.headLeft(), control.headRight());
                }
                if (!visible && !shader) throw new AssertionError("Missing halos");
                var config = Class.forName(PACKAGE + "config.Config").getField("Companion").get(null);
                config.getClass().getMethod("save").invoke(config);
                // A matching beacon may not dirty the cache. Exercise its serializer
                // explicitly rather than comparing an untouched copy to itself.
                if (Boolean.getBoolean("halo.baseline")) {
                    var cache = Class.forName(PACKAGE + "cache.BeaconCacheMapMap").getField("Companion").get(null);
                    cache.getClass().getMethod("save").invoke(cache);
                }
                System.out.println("HALOPROBE " + (visible ? "PASS " : "REVIEW ") + mode);
                step = Step.STOP;
                client.method_1592();
            }
        }
    }

    @Override public void onInitializeClient() {
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            try { tick(client); }
            catch (Throwable failure) {
                step = Step.STOP;
                System.out.println("HALOPROBE FAIL " + failure);
                failure.printStackTrace();
                client.method_1592();
            }
        });
    }
}
