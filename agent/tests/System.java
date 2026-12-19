package de.fabmax.physxjni;

public class System {
    public static void load(String path) {
        org.battly.physx.AgentTest.calls.add(path);
    }
}
