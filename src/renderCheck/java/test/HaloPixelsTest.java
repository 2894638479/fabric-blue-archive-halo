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
    private static void bloom() {
        BufferedImage scene = new BufferedImage(960, 540, BufferedImage.TYPE_INT_RGB);
        for (int side : new int[]{-1, 1}) {
            for (int y = 301; y < 341; y++) {
                for (int x = 0; x < 20; x++) {
                    scene.setRGB(480 + side * (210 + x), y, 0xffffb9ff);
                    scene.setRGB(480 + side * (125 + x), y, 0xff88fbfb);
                }
            }
            if (side < 0) check(!HaloPixels.framePasses(scene, HaloPixels.count(scene), false, true), "one side only");
        }
        check(HaloPixels.framePasses(scene, HaloPixels.count(scene), false, true), "bloom at both ring positions");
        check(!HaloPixels.framePasses(scene, HaloPixels.count(scene), false, false), "no vanilla fallback");
        check(!HaloPixels.framePasses(scene, HaloPixels.count(scene), true, true), "missing head ring");
        for (int y = 208; y < 221; y++) for (int x = 430; x < 530; x++) scene.setRGB(x, y, 0xffffffbf);
        check(HaloPixels.framePasses(scene, HaloPixels.count(scene), true, true), "bloom and head ring");
        check(!HaloPixels.framePasses(scene, HaloPixels.count(scene), false, true), "head ring in first person");
        for (int y = 301; y < 341; y++) for (int x = 605; x < 625; x++) scene.setRGB(x, y, 0xffffffff);
        check(!HaloPixels.framePasses(scene, HaloPixels.count(scene), true, true), "white is not a cyan inner ring");
    }

    public static void main(String[] args) {
        bloom();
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
        BufferedImage scene = image();
        for (int y=20; y<170; y++) for (int x=478; x<482; x++) scene.setRGB(x,y,0xff208888);
        for (int y=300; y<330; y++) for (int x=310; x<340; x++) scene.setRGB(x,y,0xff50b0c0);
        for (int y=300; y<330; y++) for (int x=620; x<650; x++) scene.setRGB(x,y,0xff50b0c0);
        check(!HaloPixels.checkLegacyScene(scene), "floating beam and rings without terrain rejected");
        check(!HaloPixels.checkLegacyScene(scene, true), "Sodium still requires terrain");
        for (int y=400; y<416; y++) for (int x=460; x<500; x++) scene.setRGB(x,y,0xffffffff);
        check(!HaloPixels.checkLegacyScene(scene, true), "white background is not iron");
        for (int y=400; y<416; y++) for (int x=460; x<472; x++) scene.setRGB(x,y,0xffcecece);
        check(!HaloPixels.checkLegacyScene(scene, true), "missing right shoulder");
        for (int y=400; y<416; y++) for (int x=488; x<500; x++) scene.setRGB(x,y,0xffe4e4e4);
        check(!HaloPixels.checkLegacyScene(scene), "vanilla iron check stays strict");
        check(HaloPixels.checkLegacyScene(scene, true), "Sodium mixed brightness iron");
        for (int y=400; y<416; y++) for (int x=460; x<500; x++) scene.setRGB(x,y,0xffbebebe);
        check(HaloPixels.checkLegacyScene(scene), "complete legacy scene");
        for (int y=20; y<170; y++) for (int x=478; x<482; x++) scene.setRGB(x,y,0);
        check(!HaloPixels.checkLegacyScene(scene), "missing beam rejected");
        check(!HaloPixels.checkVanillaFixture(scene), "fixture requires beam");
        for (int y=20; y<170; y++) for (int x=478; x<482; x++) scene.setRGB(x,y,0xff208888);
        for (int y=300; y<330; y++) for (int x=310; x<340; x++) scene.setRGB(x,y,0);
        check(!HaloPixels.checkLegacyScene(scene), "missing half of inner ring rejected");
        check(HaloPixels.checkVanillaFixture(scene), "clean fixture does not require Halo");
        System.out.println("HaloPixels synthetic tests PASS");
    }
}
