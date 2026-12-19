# PhysX-Android

Run Physics Mod on an Android ARM64 Minecraft launcher. The mod already ships Java bindings for PhysX, but its Linux library targets a desktop CPU. This project provides matching Android libraries and a small Java agent that loads them from the mod's class loader.

**For launcher developers.** These JARs don't go in the Minecraft mods folder. Players still need the original [Physics Mod](https://modrinth.com/mod/physicsmod) for their Minecraft version and loader. Physics Droid isn't required.

## Pick the binding

Choose by the SHA-256 of `de/fabmax/physxjni/Loader.class` inside the mod, not by the filename or the Minecraft version. [Agent.java](agent/src/org/battly/physx/Agent.java) lists the fingerprints we recognize.

| Embedded physx-jni | JAR | Examples of mod builds |
| --- | --- | --- |
| 0.4.15 | physx-android-0.4.15.jar | 2.6.9 for 1.16.5 and 1.17.1 |
| 1.0.0 or 1.1.0 | physx-android-1.1.0.jar | 2.6.9 for 1.18.2 and 2.12.5 for 1.18.2 to 1.19.4 |
| 2.2.2 or 2.3.2 | physx-android-2.3.2.jar | 3.0.8 and 3.0.14 for 1.20.1 |
| 2.5.1 | physx-android-2.5.1.jar | 3.1.1 for 1.21.5 and 3.2.8 for 26.4 |

This is a binding map, not a promise that every modpack between 1.16.5 and 26.4 runs. Unknown loaders, duplicate providers and Physics Droid should be left alone. Some mod loaders rewrite bytecode or hide resources; the standalone agent declines to patch unrecognized inputs.

## Integrate a release

1. Download the required archives from [Releases](https://github.com/BattlyLauncher/PhysX-Android/releases) **at build time**. Pin the tag and checksums in your project and verify each JAR against those pins.
2. Package the files under `jni/arm64-v8a/` as native libraries in your APK. Keep their filenames. Include the notices under `META-INF/licenses/`. Use an extracted native library directory, not a path inside the APK.
3. Bundle the agent JAR as an asset and copy it to your app's private storage. Pass exactly one agent to the embedded JVM before its main class. Replace both paths below with absolute paths from your Android app.

```text
-javaagent:/path/to/physx-android-1.1.0.jar=/path/to/nativeLibraryDir
```

The JVM must support Java instrumentation. The agent targets Java 8 bytecode. The 2.2.2 bridge also uses the Java 11 scene flags from 2.3.2. Launchers with their own class transformer can use just the native files. Don't run two transformers for the same binding.

Target Android 7 or newer on ARM64. For 2.5.1 use Android 10 or newer and include the scene query library. The modern upstream binaries require 4 KiB memory pages. Check the kernel page size before launch. The legacy builds use 16 KiB segment alignment.

## Build locally

Use Linux x86-64 or Windows x64, Python 3.11+, JDK 21, CMake 3.22+, Ninja, tar and Android NDK r28c. Set `ANDROID_NDK_HOME` to the NDK directory. On Windows, use a short path for `PHYSX_LEGACY_WORK` if your tools have path length limits.

```sh
python3 build.py
cd dist
sha256sum -c SHA256SUMS
```

The build runs JVM tests, checks upstream archives by SHA-256, compiles the older CPU bindings and compares their JNI exports with the corresponding desktop builds. For the newer versions it strips the official Android binaries and compiles the additional scene queries. Use `--package-only` to repackage existing outputs.

GitHub Actions builds the four JARs on pushes and pull requests. A tag starting with `v` publishes the verified artifacts and SHA256SUMS as a GitHub release. The CI tests do not run Minecraft or emulate an Android GPU.

## Credits and licenses

[TECNO BROS Studios](https://battlylauncher.com) maintains the Android integration under the [MIT license](LICENSE). It uses [physx-jni](https://github.com/fabmax/physx-jni) by Max Thiele, the [PhysX 4.1 fork](https://github.com/fabmax/PhysX4) and [PhysX](https://github.com/fabmax/PhysX). Their licenses and notices travel with the binaries. The project does not redistribute Minecraft, Physics Mod, modpacks or player data.
