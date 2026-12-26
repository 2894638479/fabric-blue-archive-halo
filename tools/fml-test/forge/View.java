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
    void refreshSection(int x, int y, int z) { mc().f_91073_.m_104793_(x, y, z); }
    boolean uploadsDone() { return mc().f_91060_.m_109825_(); }
    void command(String text) { mc().m_91403_().m_246623_(text); }
    void thirdPerson() { mc().f_91066_.m_92157_(CameraType.THIRD_PERSON_BACK); }
    void capture(String name) {
        Screenshot.m_92295_(new File("."), name, mc().m_91385_(),
                result -> System.out.println("FMLPROBE shot=" + name));
    }
    String title() { return mc().f_91080_.m_96636_().getString(); }
    void closeMenu() { mc().f_91080_.m_7379_(); }
    void stop() { mc().m_91395_(); }
}
