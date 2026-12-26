package test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Inspect the final transformation after MixinExtras late injections, not the raw handler. */
public final class FilterCheck {
    public static void verify() {
        var target = new ClassNode();
        var file = Path.of(".mixin.out/class/net/minecraft/client/renderer/LevelRenderer.class");
        try {
            new ClassReader(Files.readAllBytes(file)).accept(target, ClassReader.SKIP_DEBUG);
        } catch (IOException failure) {
            throw new AssertionError("Missing transformed LevelRenderer", failure);
        }
        int count = 0;
        for (var method : target.methods) {
            if (!method.name.equals("extractVisibleBlockEntities")) continue;
            for (var insn : method.instructions) {
                if (insn instanceof MethodInsnNode call && call.owner.equals(target.name)
                        && call.name.contains("bluearchivehalo$skipDuplicateBeacons")
                        && call.desc.equals("(Ljava/util/List;)Ljava/util/List;")) count++;
            }
        }
        if (count != 1) throw new AssertionError("Expected one section filter, found " + count);
        System.out.println("FMLPROBE section filter installed once");
    }
}
