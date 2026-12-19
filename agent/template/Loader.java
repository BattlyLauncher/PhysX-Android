package de.fabmax.physxjni;

public class Loader {
    private static final String version = "@BINDING@";
    private static boolean loaded;

    public static synchronized void load() {
        if (loaded) return;
        String library = "@LIBRARY@";
        System.load(library);
        if ("2.5.1".equals(version)) {
            System.load(new java.io.File(new java.io.File(library).getParentFile(),
                    "libbattly_physx_scene_2_5_1.so").getAbsolutePath());
        }
        // JniThreadManager calls load() again during class initialization.
        loaded = true;
        try {
            if ("0.4.15".equals(version) || "1.1.0".equals(version)) {
                physx.JniThreadManager.init();
            } else {
                physx.PlatformChecks.setPlatformBit(8);
            }
        } catch (RuntimeException | Error failure) {
            loaded = false;
            throw failure;
        }
    }
}
