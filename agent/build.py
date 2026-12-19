"""Build the Java 8 agent and run its JVM tests before packaging."""
import hashlib
import io
from pathlib import Path
import subprocess
import tempfile
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "build" / "agent"
PACKAGE = Path("org/battly/physx")
URL = "https://repo.maven.apache.org/maven2/de/fabmax/physx-jni/2.3.2/physx-jni-2.3.2.jar"
SHA256 = "d3e3b9f6b956fe2c982210783cf179be30ea1efc5415d5209cba49c9c4c4aebd"


def compile_java(output, sources, *options):
    subprocess.run(["javac", "--release", "8", "-Xlint:-options", "-g:none", "-d", output,
                    *options, *sorted(sources)], check=True)


def build(tmp):
    with urllib.request.urlopen(URL, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected physx-jni 2.3.2 archive")
    official = tmp / "official.jar"
    official.write_bytes(data)
    compile_java(OUT, (HERE / "src").rglob("*.java"))
    compile_java(tmp / "template", (HERE / "template").glob("*.java"))
    package = OUT / PACKAGE
    stub = tmp / "template/de/fabmax/physxjni/Loader.class"
    (package / "Loader.bin").write_bytes(stub.read_bytes())
    with zipfile.ZipFile(io.BytesIO(data)) as jar:
        (package / "PxSceneFlagEnum.bin").write_bytes(jar.read("physx/physics/PxSceneFlagEnum.class"))

    agent = tmp / "agent.jar"
    with zipfile.ZipFile(agent, "w") as jar:
        jar.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\n"
                     "Premain-Class: org.battly.physx.Agent\r\nPhysX-Binding: 2.3.2\r\n\r\n")
        for path in package.iterdir():
            if path.suffix in (".class", ".bin"):
                jar.write(path, path.relative_to(OUT).as_posix())

    tests = tmp / "tests"
    compile_java(tests, (HERE / "tests").rglob("*.java"), "-cp", OUT)
    # Compile a second copy with a package-local System stand-in for native calls.
    compile_java(tmp / "mock", [HERE / "template/Loader.java"], "-cp", tests)
    mock = tmp / "mock/de/fabmax/physxjni/Loader.class"
    native = tmp / "native dir"
    native.mkdir()
    lib = native / "libbattly_physx_2_3_2.so"
    header = bytes.fromhex("7f454c4602010100 0000000000000000 0300b700")
    duplicate = tmp / "duplicate.jar"
    duplicate.write_bytes(data)
    with zipfile.ZipFile(official) as jar:
        loader = jar.read("de/fabmax/physxjni/Loader.class")
    altered = loader.replace(b"2.3.2", b"2.3.9")
    if loader == altered:
        raise ValueError("Missing version constant in test fixture")
    with zipfile.ZipFile(tmp / "modified.jar", "w") as jar:
        jar.writestr("de/fabmax/physxjni/Loader.class", altered)
    droid = tmp / "droid/ca/dnamobile/physicsdroid"
    droid.mkdir(parents=True)
    (droid / "PhysicsDroidBootstrap.class").touch()
    for arch, machine, extra, expected in [
        ("aarch64", header, [], True),
        ("arm64", header, [duplicate], False),
        ("arm64", header, [tmp / "droid"], False),
        ("amd64", header, [], False),
        ("arm64", header[:18] + b"\x3e\x00", [], False),
    ]:
        lib.write_bytes(machine)
        subprocess.run(["java", "-ea", "-Dos.arch=" + arch, f"-javaagent:{agent}={native}",
                        "-cp", tests, "org.battly.physx.AgentTest", str(expected), mock,
                        official, *extra], check=True)
    print("PhysX agent JVM tests passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        build(Path(work))
