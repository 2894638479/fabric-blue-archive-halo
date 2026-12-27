package test;

import java.io.File;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.entity.BeaconBlockEntity;

/** Forge 47 and 49 use SRG production names. */
abstract class View extends Probe {
    void setScreen(Screen screen) { mc().m_91152_(screen); }
    Minecraft mc() { return Minecraft.m_91087_(); }
    boolean inWorld() { return mc().f_91074_ != null && mc().f_91073_ != null; }
    boolean hasChunk(int x, int z) { return mc().f_91073_.m_7726_().m_5563_(x, z); }
    Object screen() { return mc().f_91080_; }
    boolean hudHidden() { return mc().f_91066_.f_92062_; }
    boolean isAir(BlockPos pos) { return mc().f_91073_.m_8055_(pos).m_60795_(); }
    boolean activeBeam(BlockPos pos) {
        return mc().f_91073_.m_7702_(pos) instanceof BeaconBlockEntity beacon && !beacon.m_58702_().isEmpty();
    }
    void refreshTerrain() { mc().f_91060_.m_109818_(); }
    boolean uploadsDone() { return mc().f_91060_.m_109825_(); }
    // A burst of client setup commands can disconnect Forge 47 with
    // "Out-of-order chat packet". Use the integrated server on its own thread.
    // Keep the test player's command source and normal world permissions.
    void command(String text) {
        var server = mc().m_91092_();
        if (server == null) throw new IllegalStateException("Expected the isolated local server");
        var id = mc().f_91074_.m_20148_();
        server.execute(() -> {
            var player = server.m_6846_().m_11259_(id);
            if (player == null) throw new IllegalStateException("Missing local test player");
            server.m_129892_().m_230957_(player.m_20203_(), text);
        });
    }
    void thirdPerson() { mc().f_91066_.m_92157_(CameraType.THIRD_PERSON_BACK); }
    void capture(String name) {
        Screenshot.m_92295_(new File("."), name, mc().m_91385_(),
                result -> System.out.println("FMLPROBE shot=" + name));
    }
    String title() { return mc().f_91080_.m_96636_().getString(); }
    void closeMenu() { mc().f_91080_.m_7379_(); }
    void stop() { mc().m_91395_(); }
}
