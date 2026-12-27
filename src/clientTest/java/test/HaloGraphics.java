package test;

/** Test driver only. A pack can fail or fall back when the world is reloaded. */
public final class HaloGraphics {
    private HaloGraphics() {}

    public static void check(String marker, boolean expected) {
        try {
            // Iris and Oculus expose the same API. An enabled flag alone doesn't prove which pack rendered.
            Class<?> api = Class.forName("net.irisshaders.iris.api.v0.IrisApi");
            Object instance = api.getMethod("getInstance").invoke(null);
            boolean active = (boolean) api.getMethod("isShaderPackInUse").invoke(instance);
            if (active != expected) throw new AssertionError("Unexpected shader state: " + active);
            String pack = System.getProperty("halo.pack", "");
            if (active) {
                Object current = Class.forName("net.irisshaders.iris.Iris").getMethod("getCurrentPackName").invoke(null);
                if (pack.isBlank() || !pack.equals(current))
                    throw new AssertionError("Expected shader pack " + pack + ", got " + current);
            } else if (!pack.isEmpty()) {
                throw new AssertionError("Unexpected shader pack for disabled shaders: " + pack);
            }
            System.out.println(marker + " shaders=" + active + " pack=" + pack);
        } catch (ReflectiveOperationException ex) {
            throw new AssertionError("Cannot verify Iris shader state", ex);
        }
    }
}
