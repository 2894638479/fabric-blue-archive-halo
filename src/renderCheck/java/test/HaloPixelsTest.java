package test;

import java.awt.image.BufferedImage;

/** Dependency-free synthetic regression checks; run with java test.HaloPixelsTest. */
public final class HaloPixelsTest {
    private static BufferedImage image() {
        BufferedImage i=new BufferedImage(960,540,BufferedImage.TYPE_INT_RGB);
        // Spatially distributed magenta, including substantial coverage on both sides.
        for(int y=40;y<100;y++) for(int x=40;x<100;x++) i.setRGB(x,y,0xffff00ff);
        for(int y=40;y<100;y++) for(int x=860;x<920;x++) i.setRGB(x,y,0xffff00ff);
        return i;
    }
    private static void check(boolean condition,String name) { if(!condition) throw new AssertionError(name); }
    public static void main(String[] args) {
        BufferedImage player=image();
        for(int y=208;y<221;y++) for(int x=430;x<474;x++) player.setRGB(x,y,0xffffffbf);
        for(int y=208;y<221;y++) for(int x=486;x<530;x++) player.setRGB(x,y,0xffffffbf);
        check(HaloPixels.count(player).passes(true, true),"paired pale yellow head-ring coverage");
        check(!HaloPixels.count(player).passes(false, true),"first-person must not contain head halo");
        check(HaloPixels.count(image()).passes(false, true),"first-person magenta-only pass");
        check(!HaloPixels.count(image()).passes(true, true),"no-halo player rejected");

        BufferedImage cloud=image();
        for(int y=204;y<=224;y++) for(int x=420;x<=540;x++) cloud.setRGB(x,y,0xffffffff);
        check(!HaloPixels.count(cloud).passes(true, true),"white cloud rejected");
        BufferedImage scattered=image();
        for(int k=0;k<80;k++) scattered.setRGB(420+(k*37)%121,204+(k*11)%21,0xffffffbf);
        check(!HaloPixels.count(scattered).passes(true, true),"sparse yellow pixels rejected");
        BufferedImage oneSide=image();
        for(int y=208;y<221;y++) for(int x=430;x<475;x++) oneSide.setRGB(x,y,0xffffffbf);
        check(!HaloPixels.count(oneSide).passes(true, true),"head halo needs both sides");
        check(!HaloPixels.count(player).passes(true, false), "non-shader remains strict");
        check(!HaloPixels.count(new BufferedImage(960, 540, BufferedImage.TYPE_INT_RGB)).passes(false, true),
                "missing outer halo rejected");
        System.out.println("HaloPixels synthetic tests PASS");
    }
}
