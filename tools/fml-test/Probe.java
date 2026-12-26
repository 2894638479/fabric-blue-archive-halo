package test;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import javax.imageio.ImageIO;
import net.minecraft.core.BlockPos;
import org.lwjgl.glfw.GLFW;

/** Runs only in an isolated client with a disposable world. Never included in a Halo artifact. */
abstract class Probe {
    private static final String HALO = "io.github.u2894638479.bahalo.";
    private static final Path CONFIG = Path.of("config/blue-archive-halo-config.json");
    private static final Path SHOTS = Path.of("screenshots");
    private final String mode = System.getProperty("halo.mode");
    private final boolean preflight = "preflight".equals(mode);
    private final String renderProbe = System.getProperty("halo.renderProbe");
    Runnable renderTick;
    private final boolean shader = "shader".equals(mode);
    private final boolean edit = "edit".equals(mode);
    private final boolean full = edit || "full".equals(mode);
    // Fixed 960x540 client, GUI scale 2, English labels. Fail on a changed list
    // layout rather than treating an unrelated page as a successful navigation.
    private int entryRow;
    private static final BlockPos BEACON = new BlockPos(0, 196, 0);
    private static final BlockPos FLOOR = new BlockPos(0, 210, 25);
    private int ticks, delay, readyTicks;
    private String waitingFor;
    private boolean originalHud;
    private FileTime beforeOpen;
    private enum Step { WORLD, TERRAIN, FIXTURE, UPLOAD, TURN, PLAYER, MENU, PAGE, CLOSE, VERIFY, LIST, SELECT,
        CHILD, SPECIAL, APPLY, PREVIEW, BACK, PARENT, REOPEN, CHECK_SAVED, DONE, STOP }
    private Step step = Step.WORLD;

    void openFixtureIfReady() {}
    abstract boolean inWorld();
    abstract boolean hasChunk(int x, int z);
    abstract boolean isAir(BlockPos pos);
    abstract boolean activeBeam(BlockPos pos);
    abstract void refreshTerrain();
    abstract boolean uploadsDone();
    abstract Object screen();
    abstract boolean hudHidden();
    abstract void command(String text);
    abstract void thirdPerson();
    abstract void capture(String name);
    abstract String title();
    abstract boolean openMenu(String id);
    abstract void closeMenu();
    abstract void stop();

    private void checkRegistry() throws Exception {
        var registry = Class.forName("io.github.u2894638479.kotlinmcui.entry.DslEntryLoader");
        var entries = (Iterable<?>) registry.getMethod("getEntries").invoke(registry.getField("INSTANCE").get(null));
        int count = 0, visible = 0;
        for (var pair : entries) {
            var entry = pair.getClass().getMethod("getFirst").invoke(pair);
            var flags = pair.getClass().getMethod("getSecond").invoke(pair);
            if (entry.getClass().getName().equals(HALO + "GuiEntry")) {
                count++;
                entryRow = visible;
            }
            if ((boolean) flags.getClass().getMethod("isGui").invoke(flags)
                    || (boolean) flags.getClass().getMethod("isOverlay").invoke(flags)) visible++;
        }
        if (count != 1) throw new AssertionError("Expected one Halo UI entry, got " + count);
        System.out.println("FMLPROBE GuiEntry count=" + count);
    }

    // Drive KotlinMCUI's actual game callbacks, not the host mouse. The backend registers
    // GLFW listeners, not Screen.mouseClicked. Restore both before dispatching any event.
    private void click(int x, int y) {
        long window = GLFW.glfwGetCurrentContext();
        if (window == 0 || screen() == null) throw new AssertionError("No active UI context");
        var cursor = GLFW.glfwSetCursorPosCallback(window, null);
        GLFW.glfwSetCursorPosCallback(window, cursor);
        var button = GLFW.glfwSetMouseButtonCallback(window, null);
        GLFW.glfwSetMouseButtonCallback(window, button);
        cursor.invoke(window, x, y);
        button.invoke(window, GLFW.GLFW_MOUSE_BUTTON_LEFT, GLFW.GLFW_PRESS, 0);
        button.invoke(window, GLFW.GLFW_MOUSE_BUTTON_LEFT, GLFW.GLFW_RELEASE, 0);
        cursor.invoke(window, 940, 518); // no tooltip over the edited setting
        System.out.println("FMLPROBE click " + x + "," + y);
    }

    private void scene(String name) throws Exception {
        if (shader || mode.equals("iris-off")) {
            // Both Iris and Oculus expose the same API. Check at capture, not just boot:
            // a pack can fall back during a world reload.
            var api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
            var instance = api.getMethod("getInstance").invoke(null);
            boolean active = (boolean) api.getMethod("isShaderPackInUse").invoke(instance);
            if (active != shader) throw new AssertionError("Unexpected shader state: " + active);
            if (active) {
                Object pack = Class.forName("net.irisshaders.iris.Iris").getMethod("getCurrentPackName").invoke(null);
                if (!System.getProperty("halo.pack").equals(pack))
                    throw new AssertionError("Unexpected shader pack: " + pack);
            }
            System.out.println("FMLPROBE graphics=" + name + " shaders=" + active + " pack="
                    + System.getProperty("halo.pack", ""));
        }
        capture(name);
    }

    private Object config() throws Exception {
        return Class.forName(HALO + "config.Config").getField("Companion").get(null);
    }

    private void checkCache(boolean expected) throws Exception {
        Object companion = config();
        Object cfg = companion.getClass().getMethod("getInstance").invoke(companion);
        Object special = cfg.getClass().getMethod("getSpecial").invoke(cfg);
        if ((boolean) special.getClass().getMethod("getClientCache").invoke(special) != expected)
            throw new AssertionError("Expected clientCache=" + expected);
    }

    private void selectHalo() {
        if (!"DSL Entry".equals(title())) throw new AssertionError("Expected KotlinMCUI list");
        click(175, 104 + 112 * entryRow);
    }

    private void checkPage() throws Exception {
        if (screen() == null || !"Blue Archive Halo".equals(title()) || !hudHidden()
                || !Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
            throw new AssertionError("Expected Halo config, hidden HUD and no early save");
    }

    private void checkClosed() throws Exception {
        if (hudHidden() != originalHud) throw new AssertionError("HUD not restored");
        if (full && Files.getLastModifiedTime(CONFIG).equals(beforeOpen))
            throw new AssertionError("No save on config close");
    }

    // Never inspect Halo or framebuffer pixels to decide when to capture.
    private String pendingTerrain() {
        if (!inWorld() || isAir(FLOOR)) return "camera floor";
        for (int x = -1; x <= 1; x++)
            for (int z = -1; z <= 1; z++)
                if (isAir(new BlockPos(x, 195, z))) return "iron base";
        if (isAir(new BlockPos(0, 197, 0)) || !activeBeam(BEACON)) return "active beam";
        // The old global render queue can stay busy until allChanged() replaces
        // the culled sections. Only the rebuilt scene has to finish uploading.
        if (step == Step.UPLOAD && !uploadsDone()) return "terrain uploads";
        return null;
    }

    private boolean terrainReady() {
        String pending = pendingTerrain();
        if (pending != null) {
            if (!pending.equals(waitingFor)) System.out.println("FMLPROBE waiting for " + pending);
            waitingFor = pending;
            readyTicks = 0;
            return false;
        }
        waitingFor = null;
        return ++readyTicks >= 3;
    }

    final void tick() {
        if (step == Step.STOP) return;
        try {
            if (ticks % 200 == 0) System.out.println("FMLPROBE step=" + step + " screen=" + screen());
            if (++ticks > 2400) throw new AssertionError("Timeout: " + step + " waiting for " + waitingFor);
            if (renderTick != null && inWorld()) renderTick.run();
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
                openFixtureIfReady();
                if (!inWorld() || screen() != null) return;
                if (preflight) {
                    if (getClass().getResource("/io/github/u2894638479/bahalo/HaloMod.class") != null)
                        throw new AssertionError("Expected preflight without Halo");
                    if ((renderProbe != null) != (renderTick != null))
                        throw new AssertionError("Unexpected render probe");
                    if (renderProbe != null) checkCache(renderProbe.equals("cached"));
                    System.out.println("FMLPROBE Java " + Runtime.version().feature() + " world");
                } else {
                    checkRegistry();
                    checkCache(!mode.equals("direct"));
                    System.out.println("FMLPROBE initialCache=" + !mode.equals("direct"));
                }
                command("gamemode creative @s");
                command("time set noon");
                command("weather clear");
                command("tp @s 0.5 211 25.5 180 14");
                command("setblock 0 210 25 glass");
                step = Step.TERRAIN;
            }
            case TERRAIN -> {
                // The iron base crosses four chunks. A successful server /fill doesn't
                // mean that the client has received all four terrain packets yet.
                if (!inWorld() || isAir(FLOOR) || !hasChunk(-1, -1) || !hasChunk(-1, 0)
                        || !hasChunk(0, -1) || !hasChunk(0, 0)) return;
                System.out.println("FMLPROBE beacon chunks ready");
                command("fill -1 195 -1 1 195 1 iron_block");
                command("setblock 0 196 0 beacon");
                command("setblock 0 197 0 cyan_stained_glass");
                delay = 155;
                step = Step.FIXTURE;
            }
            case FIXTURE -> {
                if (!terrainReady()) return;
                // Sections previously culled as empty can stay absent even when
                // marked dirty. Rebuild the vanilla visibility graph once, as on Fabric.
                refreshTerrain();
                System.out.println("FMLPROBE fixture sections refreshed");
                readyTicks = 0;
                // Keep the full 240 ticks so setup chat has faded even on 26.x.
                delay = 85;
                step = Step.UPLOAD;
            }
            case UPLOAD -> {
                if (!terrainReady()) return;
                System.out.println("FMLPROBE fixture ready");
                scene("beacon.png");
                delay = 10; step = Step.TURN;
            }
            case TURN -> {
                thirdPerson();
                delay = 25; step = Step.PLAYER;
            }
            case PLAYER -> {
                scene("player.png");
                delay = 15; step = Step.MENU;
            }
            case MENU -> {
                if (preflight) {
                    // Component checks and plain loader checks never emit a full-mod PASS.
                    var first = ImageIO.read(SHOTS.resolve("beacon.png").toFile());
                    var third = ImageIO.read(SHOTS.resolve("player.png").toFile());
                    if (first.getWidth() != 960 || first.getHeight() != 540
                            || third.getWidth() != 960 || third.getHeight() != 540)
                        throw new AssertionError("Unexpected framebuffer");
                    if (renderProbe != null) {
                        if (!HaloPixels.check(first, third, false) || !HaloPixels.checkLegacyScene(first))
                            throw new AssertionError("Missing render component halo or incomplete scene");
                        System.out.println("FMLPROBE component pixels " + renderProbe);
                    } else if (!HaloPixels.checkVanillaFixture(first)) {
                        throw new AssertionError("Incomplete vanilla scene");
                    }
                    int changed = 0;
                    for (int y = 245; y < 410; y++)
                        for (int x = 432; x < 528; x++)
                            if (third.getRGB(x, y) != first.getRGB(x, y)) changed++;
                    if (changed < 1000) throw new AssertionError("Third-person frame missing");
                    System.out.println("FMLPROBE PREFLIGHT world and cameras ready");
                    step = Step.STOP;
                    stop();
                    return;
                }
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                originalHud = hudHidden();
                if (openMenu("blue_archive_halo") != full) throw new AssertionError("Wrong native config extension");
                System.out.println("FMLPROBE nativeMenu=" + full);
                delay = 35; step = full ? Step.PAGE : Step.VERIFY;
            }
            case PAGE -> {
                checkPage();
                capture("ui.png");
                delay = 20; step = Step.CLOSE;
            }
            case CLOSE -> {
                if (!Files.isRegularFile(SHOTS.resolve("ui.png"))) return;
                closeMenu();
                delay = 10; step = Step.VERIFY;
            }
            case VERIFY -> {
                checkClosed();
                if (screen() != null) throw new AssertionError("Unexpected screen after native close");
                if (!edit) { step = Step.DONE; return; }
                if (!openMenu("kotlinmcuibackend")) throw new AssertionError("Missing KotlinMCUI list");
                delay = 32; step = Step.LIST;
            }
            case LIST -> {
                if (!"DSL Entry".equals(title())) throw new AssertionError("Wrong list screen");
                capture("entries.png");
                delay = 12; step = Step.SELECT;
            }
            case SELECT -> {
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                selectHalo();
                delay = 32; step = Step.CHILD;
            }
            case CHILD -> {
                checkPage();
                System.out.println("FMLPROBE list opened Halo row=" + entryRow);
                click(95, 215);
                delay = 18; step = Step.SPECIAL;
            }
            case SPECIAL -> {
                checkPage();
                checkCache(true);
                capture("before.png");
                delay = 10; step = Step.APPLY;
            }
            case APPLY -> {
                click(400, 65);
                delay = 18; step = Step.PREVIEW;
            }
            case PREVIEW -> {
                checkPage();
                checkCache(false);
                capture("edited.png");
                click(96, 286);
                delay = 24; step = Step.BACK;
            }
            case BACK -> {
                checkPage();
                capture("preview.png");
                delay = 18; step = Step.PARENT;
            }
            case PARENT -> {
                if (!Files.isRegularFile(SHOTS.resolve("preview.png"))) return;
                var pixels = HaloPixels.count(ImageIO.read(SHOTS.resolve("preview.png").toFile()));
                if (pixels.headLeft() < 100 || pixels.headRight() < 100 || pixels.magenta() < 300)
                    throw new AssertionError("Missing preview halos");
                checkPage();
                closeMenu();
                delay = 15; step = Step.REOPEN;
            }
            case REOPEN -> {
                checkClosed();
                if (!"DSL Entry".equals(title())) throw new AssertionError("Lost KotlinMCUI parent");
                Object companion = config();
                companion.getClass().getMethod("load").invoke(companion);
                checkCache(false);
                beforeOpen = Files.getLastModifiedTime(CONFIG);
                selectHalo();
                delay = 30; step = Step.CHECK_SAVED;
            }
            case CHECK_SAVED -> {
                checkPage();
                checkCache(false);
                System.out.println("FMLPROBE preview and edit persisted clientCache=false");
                closeMenu();
                delay = 12; step = Step.DONE;
            }
            case DONE -> {
                if (edit) {
                    checkClosed();
                    if (!"DSL Entry".equals(title())) throw new AssertionError("Missing parent");
                    closeMenu();
                    if (screen() != null || hudHidden() != originalHud) throw new AssertionError("List did not close");
                }
                Object companion = config();
                if (!full) companion.getClass().getMethod("save").invoke(companion);
                companion.getClass().getMethod("load").invoke(companion);
                checkCache(!edit && !mode.equals("direct"));
                System.out.println("FMLPROBE saved/reloaded HUD restored");
                var beacon = ImageIO.read(SHOTS.resolve("beacon.png").toFile());
                var player = ImageIO.read(SHOTS.resolve("player.png").toFile());
                boolean visible = HaloPixels.check(beacon, player, shader);
                if (!shader && (!visible || !HaloPixels.checkLegacyScene(beacon, mode.equals("iris-off"))))
                    throw new AssertionError("Missing halo or incomplete scene");
                System.out.println("FMLPROBE " + (visible ? "PASS " : "REVIEW ") + mode);
                step = Step.STOP;
                stop();
            }
        }
    }
}
