#!/usr/bin/env python3
"""Build a launcher JAR for each supported native ABI."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
LEGACY = ("0.4.15", "1.1.0")
MODERN = ("2.3.2", "2.5.1")


def binding_files(version):
    ident = version.replace(".", "_")
    library = f"libbattly_physx_{ident}.so"
    if version in LEGACY:
        base = BUILD / "legacy"
        libs = {library: base / "arm64-v8a" / f"libphysx_jni_{ident}.so"}
        notices = {name: base / "licenses" / version / name
                   for name in ("LICENSE", "NOTICE.md", "LICENSE.md")}
        notices["NDK-NOTICE.txt"] = base / "licenses/NDK-NOTICE.txt"
    else:
        base = BUILD / "modern/output"
        libs = {library: base / library}
        if version == "2.5.1":
            scene = "libbattly_physx_scene_2_5_1.so"
            libs[scene] = base / scene
        notices = {name: base / "licenses" / name
                   for name in ("physx-jni/LICENSE", "physx-jni/NOTICE.md", "physx-sdk/LICENSE.md")}
    notices["PhysX-Android.txt"] = ROOT / "LICENSE"
    for name, path in libs.items():
        binary = path.read_bytes()
        if (binary[:6] != b"\x7fELF\x02\x01" or binary[16:20] != b"\x03\0\xb7\0"
                or b"Java_physx_" not in binary):
            raise ValueError(f"{path}: expected an ARM64 JNI shared library")
        yield f"jni/arm64-v8a/{name}", binary
    for name, path in notices.items():
        yield "META-INF/licenses/" + name, path.read_bytes()


def package(version):
    target = DIST / f"physx-android-{version}.jar"
    manifest = ("Manifest-Version: 1.0\r\n"
                "Premain-Class: org.battly.physx.Agent\r\n"
                f"PhysX-Binding: {version}\r\n\r\n")
    files = {"META-INF/MANIFEST.MF": manifest.encode()}
    agent = "org/battly/physx/"
    for name in ("Agent.class", "Loader.bin", "PxSceneFlagEnum.bin"):
        if name == "PxSceneFlagEnum.bin" and version != "2.3.2":
            continue
        files[agent + name] = (BUILD / "agent" / agent / name).read_bytes()
    files.update(binding_files(version))
    with zipfile.ZipFile(target, "w") as archive:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(target) as jar:
        if jar.testzip() is not None or set(jar.namelist()) != set(files):
            raise ValueError(f"Invalid JAR {target}")
    return f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-only", action="store_true", help="Reuse local build outputs")
    args = parser.parse_args()
    if not args.package_only:
        for script in ("agent/build.py", "native/build_modern.py", "native/legacy/build.py"):
            subprocess.run([sys.executable, ROOT / script], cwd=ROOT, check=True)
    DIST.mkdir(exist_ok=True)
    sums = "".join(package(version) for version in LEGACY + MODERN)
    (DIST / "SHA256SUMS").write_bytes(sums.encode("ascii"))
    print(sums, end="")


if __name__ == "__main__":
    main()
