package test;

import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.entity.BeaconBlockEntity;
import net.minecraft.client.gui.screens.TitleScreen;

/** Shared production names. Only the loader menu and version-specific view change. */
abstract class OfficialProbe extends Probe {
    private boolean waitForTitle = Boolean.getBoolean("halo.waitForTitle");

    // Quick Play can race Forge's resource listener registration (including loot modifiers).
    @Override void openFixtureIfReady() {
        if (!waitForTitle || !mc().isGameLoadFinished() || !(screen() instanceof TitleScreen)) return;
        waitForTitle = false;
        System.out.println("FMLPROBE loading fixture after title");
        mc().createWorldOpenFlows().openWorld("HaloTest", () -> {
            System.out.println("FMLPROBE FAIL opening world");
            stop();
        });
    }

    Minecraft mc() { return Minecraft.getInstance(); }
    abstract Screen screen();
    boolean inWorld() { return mc().player != null && mc().level != null; }
    // ClientLevel.hasChunk always returns true; query the actual client cache.
    boolean hasChunk(int x, int z) { return mc().level.getChunkSource().hasChunk(x, z); }
    boolean isAir(BlockPos pos) { return mc().level.getBlockState(pos).isAir(); }
    boolean activeBeam(BlockPos pos) {
        return mc().level.getBlockEntity(pos) instanceof BeaconBlockEntity beacon && !beacon.getBeamSections().isEmpty();
    }
    void refreshSection(int x, int y, int z) { mc().level.setSectionDirtyWithNeighbors(x, y, z); }
    boolean uploadsDone() { return mc().levelRenderer.hasRenderedAllSections(); }
    void command(String text) { mc().getConnection().sendCommand(text); }
    void thirdPerson() {
        mc().options.setCameraType(CameraType.THIRD_PERSON_BACK);
        if (mc().options.getCameraType() != CameraType.THIRD_PERSON_BACK)
            throw new AssertionError("Camera switch failed");
    }
    void closeMenu() { screen().onClose(); }
    void stop() { mc().stop(); }
}
