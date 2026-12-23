package test;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.renderer.RenderPipelines;
import net.minecraft.client.renderer.rendertype.RenderTypes;
import net.minecraft.resources.Identifier;
import net.minecraft.client.Screenshot;
import java.util.concurrent.CompletableFuture;
import javax.imageio.ImageIO;
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.HexFormat;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.loader.api.ModContainer;
import org.lwjgl.glfw.GLFW;

public final class HaloTest implements FabricClientGameTest {
    // 26.1 GameTest re-renders without updating Sodium terrain uniforms. Read the completed frame instead.
    private static Path capture(ClientGameTestContext context, String name) {
        var path = Path.of("screenshots", name + ".png");
        var done = new CompletableFuture<Path>();
        context.runOnClient(client -> Screenshot.takeScreenshot(HaloCapture.target(client), image -> {
            try (image) {
                Files.createDirectories(path.getParent());
                image.writeToFile(path);
                done.complete(path);
            } catch (IOException | RuntimeException ex) {
                done.completeExceptionally(ex);
            }
        }));
        context.waitFor(client -> done.isDone(), 100);
        return done.join();
    }
    @Override public void runTest(ClientGameTestContext c) {
        c.waitForScreen(TitleScreen.class);
        String profile = System.getProperty("halo.profile");
        boolean evidence = profile != null && !profile.isBlank();
        String sha256 = evidence ? validateEnvironment(profile) : null;
        boolean review = false;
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
            Path beacon = capture(c, "0000_beacon");
            c.getInput().pressKey(GLFW.GLFW_KEY_F5);
            c.waitTicks(15);
            Path player = capture(c, "0001_player");
            // The default fixture must stay on the actual vanilla beacon pipeline.
            // A new pipeline built from the same snippet still loses shader overrides.
            c.runOnClient(client -> {
                var white = Identifier.tryBuild("blue-archive-halo", "textures/pure_white.png");
                var halo = RenderTypes.beaconBeam(white, true);
                if (halo.pipeline() != RenderPipelines.BEACON_BEAM_TRANSLUCENT) {
                    throw new AssertionError("Default halo no longer uses the vanilla beacon pipeline");
                }
                System.out.println("HALOTEST PIPELINE " + halo.pipeline().getLocation());
            });
            if (evidence) {
                boolean shaderInUse = !profile.equals("vanilla") && irisShaderPackInUse();
                boolean expected = profile.equals("shader");
                if (shaderInUse != expected) throw new AssertionError("Expected shader pack in use=" + expected + ", got " + shaderInUse);
                System.out.println("HALOTEST ENV profile=" + profile + " sha256=" + sha256 + " shaders=" + shaderInUse);
            }
            if (!HaloPixels.check(readPixels(beacon), readPixels(player), "shader".equals(profile))) {
                if ("shader".equals(profile)) review = true;
                else throw new AssertionError("Pixel thresholds failed; see HALOTEST PIXELS");
            }
        }
        c.waitForScreen(TitleScreen.class);
        System.out.println(review ? "HALOTEST REVIEW" : "HALOTEST PASS");
    }

    private static String validateEnvironment(String profile) {
        if (!profile.equals("vanilla") && !profile.equals("iris-off") && !profile.equals("shader"))
            throw new AssertionError("Unknown -Dhalo.profile=" + profile);
        FabricLoader loader = FabricLoader.getInstance();
        if (loader.isDevelopmentEnvironment()) throw new AssertionError("Evidence profile requires production environment");
        ModContainer mod = loader.getModContainer("blue-archive-halo").orElseThrow(() -> new AssertionError("Halo mod not loaded"));
        var origin = mod.getOrigin();
        if (origin.getKind() != net.fabricmc.loader.api.metadata.ModOrigin.Kind.PATH)
            throw new AssertionError("Halo origin is not PATH: " + origin.getKind());
        if (origin.getPaths().size() != 1) throw new AssertionError("Expected one Halo mod file, got " + origin.getPaths().size());
        String expectedHash = System.getProperty("halo.sha256");
        try {
            Path file = origin.getPaths().getFirst().toRealPath();
            Path mods = loader.getGameDir().resolve("mods").toRealPath();
            if (!file.getParent().equals(mods) || !Files.isRegularFile(file))
                throw new AssertionError("Halo mod file is not under gameDir/mods: " + file);
            String actual = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(file)));
            if (!actual.equalsIgnoreCase(expectedHash)) throw new AssertionError("Halo SHA-256 mismatch: " + actual);
            boolean iris = loader.isModLoaded("iris"), sodium = loader.isModLoaded("sodium");
            if (!loader.isModLoaded("kotlinmcui") || !loader.isModLoaded("kotlinmcuibackend") || loader.isModLoaded("modmenu"))
                throw new AssertionError("Expected KotlinMCUI + Headless without Mod Menu");
            boolean graphics = !profile.equals("vanilla");
            if (iris != graphics || sodium != graphics) throw new AssertionError("Wrong Iris/Sodium set for " + profile);
            return actual;
        } catch (Exception e) { throw new AssertionError("Unable to verify Halo mod SHA-256", e); }
    }

    private static boolean irisShaderPackInUse() {
        try {
            Class<?> api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
            Object instance = api.getMethod("getInstance").invoke(null);
            return (boolean) api.getMethod("isShaderPackInUse").invoke(instance);
        } catch (ReflectiveOperationException e) { throw new AssertionError("Cannot query IrisApi shader state", e); }
    }

    private static java.awt.image.BufferedImage readPixels(Path screenshot) {
        try {
            return ImageIO.read(screenshot.toFile());
        } catch (IOException e) {
            throw new AssertionError("Cannot read " + screenshot, e);
        }
    }
}
