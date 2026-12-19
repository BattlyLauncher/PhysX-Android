package org.battly.physx;

import java.io.*;
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.net.URL;
import java.security.MessageDigest;
import java.security.ProtectionDomain;
import java.util.Enumeration;
import java.util.jar.JarFile;

public final class Agent implements ClassFileTransformer {
    private static final String LOADER = "de/fabmax/physxjni/Loader";
    private static final String FLAGS = "physx/physics/PxSceneFlagEnum";
    private static final String DROID = "ca/dnamobile/physicsdroid/";
    private static final String LEGACY = "2687df6076934c979eab15ea76635a34c13ae2f8e7211bd4fc71833aa1fd05df";
    private static boolean installed;
    private final String binding;
    private final byte[] template;
    private final byte[] flags;

    private Agent(String binding, byte[] template, byte[] flags) {
        this.binding = binding;
        this.template = template;
        this.flags = flags;
    }

    public static synchronized void premain(String args, Instrumentation instrumentation) {
        String arch = System.getProperty("os.arch");
        if (installed || !("aarch64".equals(arch) || "arm64".equals(arch))
                || args == null || !new File(args).isAbsolute()) return;
        try {
            URL location = Agent.class.getProtectionDomain().getCodeSource().getLocation();
            try (JarFile jar = new JarFile(new File(location.toURI()))) {
                String version = jar.getManifest().getMainAttributes().getValue("PhysX-Binding");
                if (!("0.4.15".equals(version) || "1.1.0".equals(version)
                        || "2.3.2".equals(version) || "2.5.1".equals(version))) return;
                File dir = new File(args).getCanonicalFile();
                File main = new File(dir, "libbattly_physx_" + version.replace('.', '_') + ".so");
                if (!arm64(main)) return;
                if ("2.5.1".equals(version) && !arm64(new File(dir, "libbattly_physx_scene_2_5_1.so"))) return;

                String base = "org/battly/physx/";
                byte[] stub = read(jar.getInputStream(jar.getJarEntry(base + "Loader.bin")));
                stub = substitute(stub, "@BINDING@", version);
                stub = substitute(stub, "@LIBRARY@", main.getPath());
                byte[] flags = null;
                if ("2.3.2".equals(version) && Double.parseDouble(System.getProperty("java.class.version")) >= 55) {
                    flags = read(jar.getInputStream(jar.getJarEntry(base + "PxSceneFlagEnum.bin")));
                }
                instrumentation.addTransformer(new Agent(version, stub, flags));
                installed = true;
            }
        } catch (Exception e) {
            System.err.println("PhysX agent disabled: " + e.getClass().getSimpleName());
        }
    }

    private static boolean arm64(File file) throws IOException {
        if (!file.isFile()) return false;
        try (DataInputStream in = new DataInputStream(new FileInputStream(file))) {
            byte[] h = new byte[20];
            in.readFully(h);
            return h[0] == 127 && h[1] == 'E' && h[2] == 'L' && h[3] == 'F'
                    && h[4] == 2 && h[5] == 1 && h[16] == 3 && h[17] == 0
                    && (h[18] & 255) == 183 && h[19] == 0;
        }
    }

    private static byte[] read(InputStream source) throws IOException {
        try (InputStream in = source) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[4096];
            for (int n; (n = in.read(buf)) != -1;) {
                if (out.size() + n > 65536) throw new IOException("Oversized class");
                out.write(buf, 0, n);
            }
            return out.toByteArray();
        }
    }

    // Only the compiled template is edited. Class constants use length-prefixed modified UTF-8.
    private static byte[] substitute(byte[] stub, String marker, String value) throws IOException {
        for (int i = 3; i <= stub.length - marker.length(); i++) {
            if (stub[i - 3] != 1 || stub[i - 2] != 0 || stub[i - 1] != marker.length()) continue;
            if (!marker.equals(new String(stub, i, marker.length(), "US-ASCII"))) continue;
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            out.write(stub, 0, i - 2);
            new DataOutputStream(out).writeUTF(value);
            int end = i + marker.length();
            out.write(stub, end, stub.length - end);
            return out.toByteArray();
        }
        throw new IOException("Missing template constant");
    }

    private static URL unique(ClassLoader loader, String name) throws IOException {
        Enumeration<URL> resources = loader.getResources(name + ".class");
        if (!resources.hasMoreElements()) return null;
        URL result = resources.nextElement();
        return resources.hasMoreElements() ? null : result;
    }

    private static String hash(byte[] bytes) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        StringBuilder hex = new StringBuilder(64);
        for (byte b : digest) {
            hex.append(Character.forDigit((b & 255) >>> 4, 16));
            hex.append(Character.forDigit(b & 15, 16));
        }
        return hex.toString();
    }

    static String bindingFor(String digest) {
        switch (digest) {
            case "d3068b6b96d8f4e4571b63293d6d8468e4c6671ab4e8b3f4c2ec4b82419114e8":
                return "0.4.15";
            // physx-jni 1.1.0 adds eleven exports and retains the complete 1.0.0 API.
            case "76689b8d43d0741db64496c922b59991a77191b6e1bcd3a8e74ea619be9047b9":
            case "131ba322e0fa0a1e9b31515bf5d8173ef2fd1293816138b1740dce72e0ccde62":
            case "93df89d8c6b49ae925535c7c31ca7385fc9e60e06886e14c67d11c6a6e4aa0eb":
            case "28b9872bdfabc4cd774d91560014aff9759a4e527e47b2ce25bd9c7ef96372d2":
                return "1.1.0";
            case LEGACY:
            case "94e0d87826aa78f628de910bf616e35eb1081a7da6abb5efd543c03f14db430a":
            case "e18e692911a25f1162e2ffe96a8ed0dadd1994c177525fffb941782bb6166a9a":
                return "2.3.2";
            case "df57ee6db1d9309aa1d97b66dd7cd0ae62439277eb9eca9e71ee9c74bde84208":
            case "4e24a87bc513f435a8465386f10fc7a14c7335b5f2036da2dbf38d5e129ee3eb":
                return "2.5.1";
            default:
                return null;
        }
    }

    @Override public byte[] transform(ClassLoader loader, String name, Class<?> redefining,
                                      ProtectionDomain domain, byte[] bytes) {
        boolean scene = FLAGS.equals(name);
        if (loader == null || redefining != null || !(LOADER.equals(name) || (scene && flags != null))) return null;
        try {
            URL provider = unique(loader, LOADER);
            if (provider == null || loader.getResource(DROID) != null
                    || loader.getResource(DROID + "PhysicsDroid.class") != null
                    || loader.getResource(DROID + "PhysicsDroidBootstrap.class") != null) return null;
            // Flags can be defined before Loader, so check the unmodified provider resource too.
            String digest = hash(read(provider.openStream()));
            if (!binding.equals(bindingFor(digest)) || (!scene && !digest.equals(hash(bytes)))) return null;
            if (LEGACY.equals(digest)) {
                if (flags == null) return null;
                URL enumUrl = unique(loader, FLAGS);
                if (enumUrl == null || !enumUrl.sameFile(new URL(provider, "../../../" + FLAGS + ".class"))) return null;
                if (scene && java.util.Arrays.equals(bytes, read(enumUrl.openStream()))) return flags.clone();
            }
            return scene ? null : template.clone();
        } catch (Exception unavailable) {
            return null;
        }
    }
}
