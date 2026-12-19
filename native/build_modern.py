#!/usr/bin/env python3
"""Build Android arm64-v8a libraries for 4 KiB pages (API 21+).

Set ANDROID_NDK_HOME to NDK r28c on Windows or Linux, then run
python3 native/build_modern.py [--offline]. To build offline, put the original
archives in build/modern/cache. Package the contents of build/modern/output.
"""

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile


NATIVE = Path(__file__).resolve().parent
BUILD = NATIVE.parent / "build" / "modern"
CACHE = BUILD / "cache"
OUTPUT = BUILD / "output"
MAVEN = "https://repo.maven.apache.org/maven2/de/fabmax"
REVISION = "43426eb0481b8ae27abda58b4c213da3f368395b"
SDK_SHA = "54de057df61c9b2e8c5d999f39db66632f6332adfb44f7bdab0f71133615631a"
SDK_LICENSE_SHA = "96ae5518dd2da1c31a69d222260d23abd1ce04a06f54d952d517eeeec764d5c4"
JAR_SHA = "122d8b8dc8b9b5cbecadc0e6323311540060b62075d9679540db8d3155afd500"
NOTICES = {
    "LICENSE": "0879a16adc700c9956ca0b60fbcac1fcb52310219feee827c03d7a0ab9886fbd",
    "NOTICE.md": "90bd3046b3cc71371d866458326703499d2a6b22983f88d1862b90b7f70ee872",
}
# SHA-256 of the AAR and the original, unstripped arm64 binding respectively.
BINDINGS = {
    "2.3.2": (
        "9a13442d3c36d6ce361f260f0a87003bde150381863c2285a43aabb3edbae838",
        "9411743ec0c4b46a4ae5f933669aaa2465573092aba942aadf49dc474c62ebe5",
    ),
    "2.5.1": (
        "1d3c6ac3a869681d540100e17d386e94a8dec91f7a8e9963e444b6f593f8fe3b",
        "664b43351c631d21b4d54df74e31fdd0f7ff36b904aae6713b59840ec1746e1c",
    ),
}
SCENE = "libbattly_physx_scene_2_5_1.so"


def toolchain():
    home = os.environ.get("ANDROID_NDK_HOME")
    if not home:
        raise ValueError("Set ANDROID_NDK_HOME to Android NDK r28c (28.2.13676358)")
    ndk = Path(home).resolve()
    props = (ndk / "source.properties").read_text(encoding="utf-8")
    if not re.search(r"(?m)^Pkg\.Revision\s*=\s*28\.2\.13676358\s*$", props):
        raise ValueError(f"Expected NDK r28c (28.2.13676358) at {ndk}")
    if sys.platform == "win32":
        host, ext = "windows-x86_64", ".exe"
    elif sys.platform == "linux":
        host, ext = "linux-x86_64", ""
    else:
        raise ValueError("Use the Windows or Linux NDK")
    directory = ndk / "toolchains" / "llvm" / "prebuilt" / host / "bin"
    tools = [directory / (name + ext) for name in ("clang++", "llvm-strip")]
    for tool in tools:
        if not tool.is_file():
            raise FileNotFoundError(tool)
    return tools


def verify(path, expected):
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    if sha.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch for {path}: {sha.hexdigest()}")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, name, expected, offline):
    path = CACHE / name
    if path.exists():
        verify(path, expected)
        return path
    if offline:
        raise FileNotFoundError(f"Missing offline archive: {path}")
    print(f"Downloading {name}", flush=True)
    opener = urllib.request.build_opener(NoRedirect)
    with tempfile.TemporaryDirectory(dir=CACHE) as directory:
        part = Path(directory) / name
        with opener.open(url, timeout=60) as response, part.open("xb") as dest:
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                if dest.tell() + len(chunk) > 32 * 1024 * 1024:
                    raise ValueError(f"Oversized download: {name}")
                dest.write(chunk)
        verify(part, expected)
        part.replace(path)
    return path


def maven(artifact, version, extension, expected, offline):
    name = f"{artifact}-{version}.{extension}"
    return fetch(f"{MAVEN}/{artifact}/{version}/{name}", name, expected, offline)


def extract(archive, member, path, expected=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(member) as source, path.open("xb") as dest:
        shutil.copyfileobj(source, dest)
    if expected:
        verify(path, expected)


def prepare_sdk(work, output, offline):
    sdk = fetch(f"https://codeload.github.com/fabmax/PhysX/zip/{REVISION}",
                f"PhysX-{REVISION}.zip", SDK_SHA, offline)
    prefix = f"PhysX-{REVISION}/physx/include/"
    include = work / "include"
    with zipfile.ZipFile(sdk) as archive:
        extract(archive, f"PhysX-{REVISION}/LICENSE.md",
                output / "licenses/physx-sdk/LICENSE.md", SDK_LICENSE_SHA)
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.startswith(prefix):
                continue
            parts = entry.filename[len(prefix):].split("/")
            if not all(re.fullmatch(r"[\w-][\w.-]*", part) for part in parts):
                raise ValueError(f"Unexpected header path: {entry.filename}")
            extract(archive, entry, include.joinpath(*parts))
    return include


def build(work, output, offline):
    compiler, strip = toolchain()
    jar = maven("physx-jni", "2.5.1", "jar", JAR_SHA, offline)
    with zipfile.ZipFile(jar) as archive:
        for name, sha in NOTICES.items():
            extract(archive, name, output / "licenses/physx-jni" / name, sha)

    for version, (aar_sha, native_sha) in BINDINGS.items():
        aar = maven("physx-jni-android", version, "aar", aar_sha, offline)
        raw = work / f"physx-{version}.so"
        with zipfile.ZipFile(aar) as archive:
            extract(archive, "jni/arm64-v8a/libPhysXJniBindings_64.so", raw, native_sha)
        lib = output / f"libbattly_physx_{version.replace('.', '_')}.so"
        subprocess.run([strip, "--strip-unneeded", "-o", lib, raw], check=True)

    include = prepare_sdk(work, output, offline)
    subprocess.run([
        compiler, "--target=aarch64-linux-android21", "-std=c++17", "-shared",
        "-fPIC", "-Os", "-DNDEBUG", "-fvisibility=hidden", "-fno-exceptions",
        "-fno-rtti", "-nostdlib++", "-Wl,--no-undefined,-z,max-page-size=4096,-s",
        f"-Wl,-soname,{SCENE}", "-isystem", include, NATIVE / "scene/SceneDebug.cpp",
        "-o", output / SCENE,
    ], check=True, cwd=work)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="use only verified cached archives")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as directory:
        work = Path(directory)
        output = work / "output"
        build(work, output, args.offline)
        # Keep the last complete build available until every tool has succeeded.
        previous = work / "previous"
        if OUTPUT.exists():
            OUTPUT.rename(previous)
        try:
            output.rename(OUTPUT)
        except OSError:
            if previous.exists():
                previous.rename(OUTPUT)
            raise
    for path in sorted(OUTPUT.rglob("*")):
        if path.is_file():
            print(f"{path.relative_to(OUTPUT)}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        sys.exit(f"Build failed: {error}")
