package org.battly.physx;

import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

public class AgentTest extends ClassLoader {
    public static final List<String> calls = new ArrayList<>();
    public static Method load;

    private Class<?> define(byte[] code) {
        return defineClass("de.fabmax.physxjni.Loader", code, 0, code.length);
    }

    private static boolean transformed(URL... urls) throws Exception {
        try (URLClassLoader mod = new URLClassLoader(urls, null)) {
            Class<?> actual = Class.forName("de.fabmax.physxjni.Loader", false, mod);
            assert actual.getClassLoader() == mod;
            return Modifier.isSynchronized(actual.getMethod("load").getModifiers());
        }
    }

    public static void main(String[] args) throws Exception {
        URL[] urls = new URL[args.length - 2];
        for (int i = 0; i < urls.length; i++) urls[i] = Paths.get(args[i + 2]).toUri().toURL();
        boolean patched = transformed(urls);
        assert patched == Boolean.parseBoolean(args[0]) : "unexpected transformation: " + patched;
        assert !transformed(new URL(urls[0], "modified.jar"));
        assert Agent.bindingFor("unknown") == null;
        assert "1.1.0".equals(Agent.bindingFor("76689b8d43d0741db64496c922b59991a77191b6e1bcd3a8e74ea619be9047b9"));
        assert "1.1.0".equals(Agent.bindingFor("131ba322e0fa0a1e9b31515bf5d8173ef2fd1293816138b1740dce72e0ccde62"));
        if (!patched) return;
        Method replace = Agent.class.getDeclaredMethod("substitute", byte[].class, String.class, String.class);
        replace.setAccessible(true);
        for (String version : new String[]{"0.4.15", "1.1.0", "2.3.2", "2.5.1"}) {
            byte[] mock = Files.readAllBytes(Paths.get(args[1]));
            String path = Paths.get("native dir", "libbattly_physx_" + version.replace('.', '_') + ".so")
                    .toAbsolutePath().toString();
            mock = (byte[]) replace.invoke(null, mock, "@BINDING@", version);
            mock = (byte[]) replace.invoke(null, mock, "@LIBRARY@", path);
            load = new AgentTest().define(mock).getMethod("load");
            calls.clear();
            load.invoke(null);
            load.invoke(null);
            assert calls.get(0).equals(path);
            if ("2.5.1".equals(version)) {
                assert calls.size() == 3;
                assert calls.get(1).equals(path.replace("physx_", "physx_scene_"));
            } else {
                assert calls.size() == 2;
            }
            assert calls.get(calls.size() - 1).equals(version.startsWith("2.") ? "bit:8" : "thread");
        }
    }
}
