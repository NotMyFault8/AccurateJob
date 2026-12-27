"""Build llama-server, the program that runs the models which come with AccurateJob, from one fixed version of llama.cpp.

    python scripts/build_llama.py          → .runtime/llama/llama-server and the licenses that go with it

Needs git, cmake and a C++ compiler (on a Mac: the Xcode command line tools). scripts/build_app.py runs it and puts the result into
the app; in a project folder AccurateJob finds it where it is. The commit is the check: git refuses files that don't belong to it.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO, TAG, COMMIT = "https://github.com/ggml-org/llama.cpp", "b13636", "20ec61bb6296e42c27a8fb0e95baf6e7792897f0"
OUT = ROOT / ".runtime/llama"
PROGRAM = "llama-server"
MIN_MACOS = "14.0"                          # the same as the app
# One program without libraries of its own, for every Mac with an Apple chip: nothing is tuned to the computer that builds it,
# and nothing is fetched while building. It can't download models itself (no TLS); AccurateJob does that and checks them.
OPTIONS = {"CMAKE_BUILD_TYPE": "Release", "BUILD_SHARED_LIBS": "OFF", "GGML_NATIVE": "OFF", "GGML_OPENMP": "OFF", "GGML_CCACHE": "OFF",
           "LLAMA_OPENSSL": "OFF", "LLAMA_BUILD_UI": "OFF", "LLAMA_USE_PREBUILT_UI": "OFF", "LLAMA_BUILD_TESTS": "OFF",
           "LLAMA_BUILD_EXAMPLES": "OFF", "LLAMA_BUILD_APP": "OFF", "LLAMA_BUILD_IS_DEV": "OFF"}
MAC = {"CMAKE_OSX_DEPLOYMENT_TARGET": MIN_MACOS, "CMAKE_OSX_ARCHITECTURES": "arm64", "GGML_METAL": "ON", "GGML_METAL_EMBED_LIBRARY": "ON",
       "GGML_CPU_ARM_ARCH": "armv8.4-a+dotprod+fp16"}                      # what the first Apple chip for Macs already has


def built(out: Path = OUT) -> bool:
    mark = out / "VERSION"
    return (out / PROGRAM).is_file() and mark.is_file() and mark.read_text(encoding="utf-8").strip() == f"llama.cpp {TAG} {COMMIT}"


def licenses(src: Path) -> str:
    """llama.cpp's own license and those of everything that is built into it."""
    files = [src / "LICENSE", *sorted((src / "licenses").glob("LICENSE*")), *sorted((src / "vendor").rglob("LICENSE*"))]
    return "\n\n".join(f"===== llama.cpp/{p.relative_to(src).as_posix()}\n\n{p.read_text(encoding='utf-8').strip()}" for p in files) + "\n"


def build(out: Path = OUT) -> Path:
    """Path of the finished program. Built once; a new version number above builds it again."""
    if built(out):
        return out / PROGRAM
    for tool in ("git", "cmake"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} is needed to build llama.cpp (on a Mac: xcode-select --install, brew install cmake)")
    with tempfile.TemporaryDirectory() as tmp:
        src, work = Path(tmp) / "src", Path(tmp) / "build"
        src.mkdir()
        subprocess.run(["git", "init", "-q", str(src)], check=True)
        subprocess.run(["git", "-C", str(src), "fetch", "-q", "--depth", "1", REPO, COMMIT], check=True)
        subprocess.run(["git", "-C", str(src), "-c", "advice.detachedHead=false", "checkout", "-q", COMMIT], check=True)
        options = OPTIONS | (MAC if platform.system() == "Darwin" else {})
        subprocess.run(["cmake", "-S", str(src), "-B", str(work), *(f"-D{k}={v}" for k, v in options.items())], check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["cmake", "--build", str(work), "--config", "Release", "--target", PROGRAM, "-j", str(os.cpu_count() or 2)], check=True,
                       stdout=subprocess.DEVNULL)
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        shutil.copy2(work / "bin" / PROGRAM, out / PROGRAM)
        subprocess.run(["strip", *(["-x"] if platform.system() == "Darwin" else []), str(out / PROGRAM)], check=True)
        (out / "LICENSES.txt").write_text(licenses(src), encoding="utf-8")
        (out / "VERSION").write_text(f"llama.cpp {TAG} {COMMIT}\n", encoding="utf-8")
    return out / PROGRAM


if __name__ == "__main__":
    path = build()
    print(f"{path} ({path.stat().st_size / 1e6:.0f} MB)")
