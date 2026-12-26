package test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import javax.imageio.ImageIO;

/** Runs only in an isolated client with a disposable world. No Kotlin on the test classpath. */
abstract class Probe {
    private static final String HALO = "io.github.u2894638479.bahalo.";
    private static final Path CONFIG = Path.of("config/blue-archive-halo-config.json");
    private static final Path SHOTS = Path.of("screenshots");
    private final boolean full = Boolean.getBoolean("halo.full");
    private int ticks, delay;
    private boolean originalHud;
    private FileTime beforeOpen;
    private enum Step { WORLD, BEACON, TURN, PLAYER, MENU, PAGE, CLOSE, VERIFY, STOP }
    private Step step = Step.WORLD;

    abstract boolean inWorld();
    abstract Object screen();
    abstract boolean hudHidden();
    abstract void command(String text);
    abstract void thirdPerson();
    abstract void capture(String name);
    abstract boolean openMenu();
    abstract void closeMenu();
    abstract void stop();

    private void checkRegistry() throws Exception {
        var registry = Class.forName("io.github.u2894638479.kotlinmcui.entry.DslEntryLoader");
        var entries = (Iterable<?>) registry.getMethod("getEntries").invoke(registry.getField("INSTANCE").get(null));
        int count = 0;
        for (var pair : entries) {
            var entry = pair.getClass().getMethod("getFirst").invoke(pair);
            if (entry.getClass().getName().equals(HALO + "GuiEntry")) count++;
        }
        if (count != 1) throw new AssertionError("Expected one Halo UI entry, got " + count);
        System.out.println("FMLPROBE GuiEntry count=" + count);
    }

    final void tick() {
        if (step == Step.STOP) return;
        try {
            if (ticks % 200 == 0) System.out.println("FMLPROBE step=" + step + " screen=" + screen());
            if (++ticks > 2400) throw new AssertionError("Timeout: " + step);
            if (delay > 0) { delay--; return; }
            runStep();
        } catch (Throwable failure) {
            System.out.println("FMLPROBE FAIL " + step + ": " + failure);
            failure.printStackTrace();
            step = Step.STOP;
            stop();
        }
    }

    private void runStep() throws Exception {
        switch (step) {
            case WORLD -> {
                if (!inWorld() || screen() != null) return;
                checkRegistry();
                command("gamemode creative @s");
                command("time set noon");
                command("weather clear");
                command("tp @s 0.5 211 25.5 180 14");
                command("setblock 0 210 25 glass");
                command("fill -1 195 -1 1 195 1 iron_block");
                command("setblock 0 196 0 beacon");
                command("setblock 0 197 0 cyan_stained_glass");
                delay = 180; step = Step.BEACON;
            }
            case BEACON -> {
                capture("beacon.png");
                delay = 10; step = Step.TURN;
            }
            case TURN -> {
                thirdPerson();
                delay = 25; step = Step.PLAYER;
            }
            case PLAYER -> {
                capture("player.png");
                delay = 15; step = Step.MENU;
            }
            case MENU -> {
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                originalHud = hudHidden();
                if (openMenu() != full) throw new AssertionError("Wrong native config extension");
                System.out.println("FMLPROBE nativeMenu=" + full);
                delay = 35; step = full ? Step.PAGE : Step.VERIFY;
            }
            case PAGE -> {
                if (screen() == null || !hudHidden() || !Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                    throw new AssertionError("Expected open config, hidden HUD and no early save");
                capture("ui.png");
                delay = 20; step = Step.CLOSE;
            }
            case CLOSE -> {
                if (!Files.isRegularFile(SHOTS.resolve("ui.png"))) return;
                closeMenu();
                delay = 10; step = Step.VERIFY;
            }
            case VERIFY -> {
                if (screen() != null || hudHidden() != originalHud) throw new AssertionError("HUD not restored");
                if (full && Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
                    throw new AssertionError("No save on config close");
                var config = Class.forName(HALO + "config.Config").getField("Companion").get(null);
                config.getClass().getMethod("save").invoke(config);
                config.getClass().getMethod("load").invoke(config);
                System.out.println("FMLPROBE saved/reloaded HUD restored");
                var beacon = ImageIO.read(SHOTS.resolve("beacon.png").toFile());
                var player = ImageIO.read(SHOTS.resolve("player.png").toFile());
                if (!HaloPixels.check(beacon, player, false) || !HaloPixels.checkLegacyScene(beacon))
                    throw new AssertionError("Missing halo or incomplete scene");
                System.out.println("FMLPROBE PASS " + (full ? "full" : "headless"));
                step = Step.STOP;
                stop();
            }
        }
    }
}
