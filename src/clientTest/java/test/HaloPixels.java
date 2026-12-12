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

    public static boolean check(BufferedImage beacon, BufferedImage player, boolean shader) {
        Counts a = count(beacon), b = count(player);
        System.out.printf("HALOTEST PIXELS beacon magenta=%d yellow=%d player magenta=%d yellow=%d"
                + " beaconHead=%d/%d playerHead=%d/%d%n", a.magenta, a.yellow, b.magenta, b.yellow,
                a.headLeft, a.headRight, b.headLeft, b.headRight);
        return a.passes(false, shader) && b.passes(true, shader);
    }

    /** Replay two ordered PNGs (beacon/first-person, then player/third-person). */
    public static void main(String[] args) throws IOException {
        if (args.length != 3 || !(args[0].equals("shader") || args[0].equals("vanilla")))
            throw new IllegalArgumentException("usage: HaloPixels shader|vanilla beacon.png player.png");
        boolean ok = check(ImageIO.read(Path.of(args[1]).toFile()), ImageIO.read(Path.of(args[2]).toFile()),
                args[0].equals("shader"));
        System.out.println(ok ? "HALOTEST PASS" : "HALOTEST REVIEW");
        if (!ok) System.exit(1);
    }
}
