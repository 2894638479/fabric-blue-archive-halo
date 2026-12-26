package test;

import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;

/** Shared production names. Only the loader menu and version-specific view change. */
abstract class OfficialProbe extends Probe {
    Minecraft mc() { return Minecraft.getInstance(); }
    abstract Screen screen();
    boolean inWorld() { return mc().player != null && mc().level != null; }
    void command(String text) { mc().getConnection().sendCommand(text); }
    void thirdPerson() {
        mc().options.setCameraType(CameraType.THIRD_PERSON_BACK);
        if (mc().options.getCameraType() != CameraType.THIRD_PERSON_BACK)
            throw new AssertionError("Camera switch failed");
    }
    void closeMenu() { screen().onClose(); }
    void stop() { mc().stop(); }
}
