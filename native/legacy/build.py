"""Build the legacy fabmax CPU bindings with the Android NDK on Windows or Linux."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request

sys.dont_write_bytecode = True
from port import port

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "build/legacy"
WORK = Path(os.environ.get("PHYSX_LEGACY_WORK") or OUT / "work").resolve()
NDK_VERSION = "28.2.13676358"

# Neither release has a git tag. These are the release merges and the exact
# PhysX gitlinks in their trees. fabmax moved the 4.1 fork from PhysX to PhysX4.
RELEASES = {
    "1.1.0": {
        "physx-jni": ("be9bfcd306200155ecdcbffc76a985ae583e624c",
                      "85fd71eecf58dd9aa93a243863b454636c58c228c73af0b085e7d543eb729d88"),
        "PhysX4": ("5951e9dbe1e4d003bb7524cfa6aeca19356dc838",
                   "d3a9a7f3395756799f6a51a96c13977dc6f20274796bd2cd80f993fd4f706b4c"),
    },
    "0.4.15": {
        "physx-jni": ("b0de814ddee9da1633dc927adf15bdf9c6dc6bc7",
                      "4d6256dd6d499b8b7b0a56e9938000e1a4262cfd071a7c7f699cc1cd088d8109"),
        "PhysX4": ("f05e987d67bd0447d4f6c925b40a512e950098a5",
                   "1602e89b0deb230a122bd78686cc09b3f3edf8d4eb6e9ddc0702381997b5062f"),
    },
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive(repo, commit, expected):
    path = WORK / f"{repo}-{commit}.tar.gz"
    if not path.exists():
        url = f"https://codeload.github.com/fabmax/{repo}/tar.gz/{commit}"
        print("Downloading", url, flush=True)
        partial = path.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=180) as src, partial.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        if sha256(partial) != expected:
            raise ValueError(f"Bad SHA-256: {url}")
        partial.replace(path)
    elif sha256(path) != expected:
        raise ValueError(f"Bad cached archive: {path}")
    return path


def sources(version, root):
    root.mkdir(parents=True, exist_ok=True)
    release = RELEASES[version]
    jni = archive("physx-jni", *release["physx-jni"])
    sdk = archive("PhysX4", *release["PhysX4"])
    with tarfile.open(jni) as files:
        for member in files:
            name = member.name.split("/", 1)[-1]
            if name in ("LICENSE", "NOTICE.md", "build.gradle.kts"):
                dest = root / name
            elif name.endswith(("/linux/libPhysXJniBindings_64.so",
                                "/linux64/libPhysXJniBindings_64.so")):
                # The desktop binary is only a reference for the exported JNI names.
                dest = root / "reference.so"
            else:
                continue
            with files.extractfile(member) as src, dest.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    if f'version = "{version}"' not in (root / "build.gradle.kts").read_text():
        raise ValueError("Unexpected physx-jni release")
    prefix = "PhysX4-" + release["PhysX4"][0]
    paths = ["physx/source", "physx/include", "pxshared/include",
             "externals/cmakemodules", "LICENSE.md"]
    subprocess.run(["tar", "-xzf", sdk, "-C", root, "--strip-components=1",
                    *(f"{prefix}/{name}" for name in paths)], check=True)
    port(root)


def verify(lib, reference, tools):
    def names(file):
        output = subprocess.check_output([tools / "llvm-nm", "-D", "--defined-only", "-j", file],
                                         text=True)
        return {name for name in output.splitlines() if name.startswith("Java_")}

    actual = names(lib)
    expected = names(reference)
    if not expected or actual != expected:
        raise ValueError(f"JNI mismatch: missing={expected - actual}, extra={actual - expected}")
    info = subprocess.check_output([tools / "llvm-readelf", "-hlWd", lib], text=True)
    loads = [line.split() for line in info.splitlines() if line.strip().startswith("LOAD ")]
    if not loads or "AArch64" not in info or f"[{lib.name}]" not in info:
        raise ValueError("Wrong architecture or SONAME")
    for load in loads:
        if int(load[-1], 16) < 16384 or (int(load[1], 16) - int(load[2], 16)) % 16384:
            raise ValueError(f"Not 16 KB aligned: {load}")
    needed = set(re.findall(r"NEEDED.*?\[(.*?)\]", info))
    if needed - {"libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so"}:
        raise ValueError(f"Unexpected dependencies: {needed}")
    print(f"{lib.name}: {len(actual)} JNI exports, {lib.stat().st_size} bytes, SHA256 {sha256(lib)}")


def build(version, ndk, jobs):
    root = WORK / version
    sources(version, root)
    obj = root / "obj"
    ident = version.replace(".", "_")
    subprocess.run(["cmake", "-S", HERE, "-B", obj, "-G", "Ninja",
                    f"-DCMAKE_TOOLCHAIN_FILE={ndk.as_posix()}/build/cmake/android.toolchain.cmake",
                    "-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-24",
                    "-DANDROID_STL=c++_static", "-DCMAKE_BUILD_TYPE=Release",
                    f"-DSDK={root.as_posix()}", f"-DVERSION_ID={ident}"], check=True)
    subprocess.run(["cmake", "--build", obj, "--parallel", str(jobs),
                    "--target", "bindings"], check=True)
    host = "windows" if os.name == "nt" else "linux"
    tools = ndk / f"toolchains/llvm/prebuilt/{host}-x86_64/bin"
    lib = root / f"libphysx_jni_{ident}.so"
    subprocess.run([tools / "llvm-strip", "--strip-unneeded", "-o", lib, obj / lib.name], check=True)
    verify(lib, root / "reference.so", tools)
    licenses = OUT / "licenses" / version
    licenses.mkdir(parents=True, exist_ok=True)
    for name in ("LICENSE", "NOTICE.md", "LICENSE.md"):
        shutil.copyfile(root / name, licenses / name)
    shutil.copyfile(ndk / "NOTICE", OUT / "licenses/NDK-NOTICE.txt")
    dest = OUT / "arm64-v8a"
    dest.mkdir(exist_ok=True)
    if not (dest / lib.name).exists() or sha256(dest / lib.name) != sha256(lib):
        pending = dest / (lib.name + ".tmp")
        shutil.copyfile(lib, pending)
        pending.replace(dest / lib.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=RELEASES, action="append", help="Repeat or omit for both")
    parser.add_argument("--ndk", type=Path)
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 2))
    args = parser.parse_args()
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    if not sdk and os.name == "nt":
        sdk = Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk"
    ndk = args.ndk or (Path(sdk) / "ndk" / NDK_VERSION if sdk else None)
    if not ndk and os.getenv("ANDROID_NDK_HOME"):
        ndk = Path(os.environ["ANDROID_NDK_HOME"])
    if not ndk or not (ndk / "source.properties").is_file():
        parser.error(f"Specify --ndk pointing at NDK {NDK_VERSION}")
    if f"Pkg.Revision = {NDK_VERSION}" not in (ndk / "source.properties").read_text():
        parser.error(f"Expected NDK {NDK_VERSION}")
    for version in args.version or RELEASES:
        build(version, ndk.resolve(), args.jobs)


if __name__ == "__main__":
    main()
