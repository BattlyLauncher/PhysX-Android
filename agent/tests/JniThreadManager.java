package physx;

import org.battly.physx.AgentTest;

public class JniThreadManager {
    public static boolean init() {
        AgentTest.calls.add("thread");
        try {
            AgentTest.load.invoke(null);
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
        return true;
    }
}
