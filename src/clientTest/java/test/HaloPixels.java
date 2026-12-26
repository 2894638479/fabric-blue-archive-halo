package test;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.Path;

/** Pure pixel classifier shared by the client test and the command-line replay. */
public final class HaloPixels {
    private HaloPixels() {}

    public record Counts(int magenta, int yellow, int magentaLeft, int magentaRight,
                         int headLeft, int headRight) {
        public boolean passes(boolean thirdPerson, boolean shader) {
            if (magenta < 300) return false;
            if (!shader) return thirdPerson ? yellow >= 30 : yellow <= 20;
            if (magentaLeft < 50 || magentaRight < 50) return false;
            return shaderHead(thirdPerson);
        }

        private boolean shaderHead(boolean thirdPerson) {
            return thirdPerson ? headLeft >= 100 && headRight >= 100 : headLeft + headRight <= 20;
        }
    }

    public static Counts count(BufferedImage image) {
        int magenta = 0, yellow = 0, left = 0, right = 0, headLeft = 0, headRight = 0;
        int width = image.getWidth(), height = image.getHeight();
        for (int y = 0; y < height; y++) {
            for (int x = 0; x < width; x++) {
                int rgb = image.getRGB(x, y);
                int r = (rgb >>> 16) & 255, g = (rgb >>> 8) & 255, b = rgb & 255;
                if (r > 190 && b > 190 && g < 140) {
                    magenta++;
                    if (x < width / 2) left++; else right++;
                }
                if (y < height / 2 && r > 200 && g > 200 && b < 90) yellow++;
                // Fixed camera: sample both wings of the head ring, not clouds or the central beam.
                // BSL bloom shifts yellow to ~ (255,255,191). White is not evidence of a halo.
                int fx = x * 960 / width, fy = y * 540 / height;
                int dx = Math.abs(fx - 480);
                if (dx >= 15 && dx <= 62 && fy >= 201 && fy <= 227
                        && r > 200 && g > 200 && Math.min(r, g) - b >= 40) {
                    if (fx < 480) headLeft++; else headRight++;
                }
            }
        }
        return new Counts(magenta, yellow, left, right, headLeft, headRight);
    }

    /** Fixed first-person legacy probe only. The magenta outer ring can survive even
     * when the iron platform is missing, or when the vanilla beam was suppressed. */
    public static boolean checkLegacyScene(BufferedImage image) {
        return checkLegacyScene(image, false);
    }

    public static boolean checkLegacyScene(BufferedImage image, boolean sodium) {
        return checkScene(image, sodium, true);
    }

    /** Only for a clean loader preflight. Not evidence that Halo renders. */
    public static boolean checkVanillaFixture(BufferedImage image) {
        return checkScene(image, false, false);
    }

    private static boolean checkScene(BufferedImage image, boolean sodium, boolean rings) {
        int base = 0, beam = 0, left = 0, right = 0;
        int ironLeft = 0, ironRight = 0;
        for (int y = 20; y < 416; y++) {
            for (int x = 290; x < 670; x++) {
                int rgb = image.getRGB(x * image.getWidth() / 960, y * image.getHeight() / 540);
                int r = (rgb >>> 16) & 255, g = (rgb >>> 8) & 255, b = rgb & 255;
                // Top surface, above the part sometimes occluded by the outer ring.
                if (y >= 400 && x >= 460 && x < 500 && r >= 160 && r <= 220
                        && Math.abs(r - g) < 25 && Math.abs(r - b) < 25) base++;
                // Sodium brightens the iron texture (up to RGB 231 in the 1.21.1 control).
                // Look for dense neutral coverage on BOTH exposed 12x16 shoulders.
                // Do not count a white sky or the beacon in the center as a platform.
                if (sodium && y >= 400 && r >= 160 && r <= 235
                        && Math.abs(r - g) <= 4 && Math.abs(r - b) <= 4) {
                    if (x >= 460 && x < 472) ironLeft++;
                    if (x >= 488 && x < 500) ironRight++;
                }
                if (Math.min(g, b) - r < 45 || r >= 120 || Math.min(g, b) < 95) continue;
                if (y < 175 && x >= 476 && x < 484) beam++;
                if (y >= 250 && y < 385) {
                    if (x < 450) left++;
                    if (x >= 510) right++;
                }
            }
        }
        System.out.printf("HALOPROBE SCENE PIXELS base=%d beam=%d inner=%d/%d%n", base, beam, left, right);
        if (sodium) System.out.printf("HALOPROBE IRON shoulders=%d/%d%n", ironLeft, ironRight);
        boolean platform = base >= 350 || (sodium && base >= 150 && ironLeft >= 150 && ironRight >= 150);
        return platform && beam >= 300 && (!rings || (left >= 500 && right >= 500));
    }

    // Bloom can lift the outer ring's green channel above 140. Only accept that
    // alternative in the fixed shader scene, with BOTH nested colors on each side.
    // Keep the original head-ring test and the non-shader thresholds unchanged.
    static boolean framePasses(BufferedImage image, Counts counts, boolean thirdPerson, boolean shader) {
        if (counts.passes(thirdPerson, shader)) return true;
        if (!shader || !counts.shaderHead(thirdPerson)) return false;
        for (int side : new int[]{-1, 1}) {
            int inner = 0, outer = 0;
            for (int y = 276; y <= 360; y++) {
                for (int dx = 90; dx < 290; dx++) {
                    int rgb = image.getRGB((480 + side * dx) * image.getWidth() / 960, y * image.getHeight() / 540);
                    int r = (rgb >>> 16) & 255, g = (rgb >>> 8) & 255, b = rgb & 255;
                    if (dx < 175 && Math.min(g, b) > 210 && Math.min(g, b) - r >= 60) inner++;
                    if (dx >= 190 && Math.min(r, b) > 220 && Math.min(r, b) - g >= 55) outer++;
                }
            }
            if (inner < 500 || outer < 500) return false;
        }
        System.out.println("HALOTEST BLOOM nested ring check passed thirdPerson=" + thirdPerson);
        return true;
    }

    public static boolean check(BufferedImage beacon, BufferedImage player, boolean shader) {
        Counts a = count(beacon), b = count(player);
        System.out.printf("HALOTEST PIXELS beacon magenta=%d yellow=%d player magenta=%d yellow=%d"
                + " beaconHead=%d/%d playerHead=%d/%d%n", a.magenta, a.yellow, b.magenta, b.yellow,
                a.headLeft, a.headRight, b.headLeft, b.headRight);
        return framePasses(beacon, a, false, shader) && framePasses(player, b, true, shader);
    }

    /** Replay two ordered PNGs (beacon/first-person, then player/third-person). */
    public static void main(String[] args) throws IOException {
        if (args.length != 3 || !java.util.Set.of("shader", "vanilla", "legacy", "legacy-iris").contains(args[0]))
            throw new IllegalArgumentException("usage: HaloPixels shader|vanilla|legacy|legacy-iris beacon.png player.png");
        var beacon = ImageIO.read(Path.of(args[1]).toFile());
        boolean ok = check(beacon, ImageIO.read(Path.of(args[2]).toFile()), args[0].equals("shader"));
        if (args[0].startsWith("legacy")) ok &= checkLegacyScene(beacon, args[0].equals("legacy-iris"));
        System.out.println(ok ? "HALOTEST PASS" : "HALOTEST REVIEW");
        if (!ok) System.exit(1);
    }
}
