"""Apply narrowly scoped Android fixes to a fresh, pinned PhysX 4.1 tree."""

from pathlib import Path


def replace(path: Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != count:
        raise ValueError(f"Unexpected source in {path}: expected {count} occurrences of {old!r}")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def port(sdk: Path) -> None:
    src = sdk / "physx/source"
    # Clang validates both template branches. Use PhysX's constant-lane fallback.
    neon = src / "foundation/include/unix/neon/PsUnixNeonInlineAoS.h"
    replace(neon, "V4SplatElement(Vec4V a)\n{\n#if PX_UWP",
            "V4SplatElement(Vec4V a)\n{\n#if PX_UWP || defined(__aarch64__)")
    # Use the same CPU-only path as upstream macOS and WebAssembly.
    web = src / "physxwebbindings/src/PhysXJs.h"
    condition = "defined(__EMSCRIPTEN__) || defined(__APPLE__)"
    replace(web, condition, condition + " || defined(__ANDROID__)", 2)
    glue = src / "physxjnibindings/src/glue.h"
    # 0.4.15 uses AttachCurrentThread, 1.1.0 uses AttachCurrentThreadAsDaemon.
    replace(glue, "((void**) &env, NULL)", "(&env, NULL)")
