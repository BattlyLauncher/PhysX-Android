package physx;

public class PlatformChecks {
    public static void setPlatformBit(int bit) {
        org.battly.physx.AgentTest.calls.add("bit:" + bit);
    }
}
