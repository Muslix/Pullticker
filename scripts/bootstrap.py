# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Shared setup inside the project venv on Linux, WSL2 and Windows."""

import argparse
import ctypes
import os
import shutil
import subprocess
import sys


def has_cuda():
    if os.getenv("PULLTICKER_GPU") == "0":
        return False
    try:
        driver = ctypes.CDLL("nvcuda.dll" if os.name == "nt" else "libcuda.so.1")
        count = ctypes.c_int()
        return (
            driver.cuInit(0) == 0
            and driver.cuDeviceGetCount(ctypes.byref(count)) == 0
            and count.value > 0
        )
    except (OSError, AttributeError):
        return False


def install(*args):
    if shutil.which("uv"):
        command = ["uv", "pip", "install", "--python", sys.executable]
    else:
        command = [sys.executable, "-m", "pip", "install"]
    subprocess.run([*command, *args], check=True)


def python(*args):
    subprocess.run([sys.executable, *args], check=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if sys.prefix == sys.base_prefix:
        parser.error("Use setup.cmd or ./setup.sh to create the project venv.")
    os.environ.update(PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", OMP_WAIT_POLICY="PASSIVE")
    install("-r", "scripts/requirements.txt", "-r", "scripts/requirements-inventory.txt")
    if args.test:
        python("-m", "unittest", "discover")
        subprocess.run(["node", "tests/test-opening.cjs"], check=True)
        return
    if has_cuda():
        print("NVIDIA GPU detected. Installing optional CUDA support.", flush=True)
        try:
            install("-r", "scripts/requirements-gpu.txt")
            try:
                python("-c", "from pullticker.recognition.gpu_search import probe; probe()")
            except subprocess.CalledProcessError:
                print("Trying CUDA 12 runtime libraries in the project venv.", flush=True)
                install("nvidia-cuda-nvrtc-cu12", "nvidia-cuda-runtime-cu12", "nvidia-cublas-cu12")
                python("-c", "from pullticker.recognition.gpu_search import probe; probe()")
        except subprocess.CalledProcessError:
            print("CUDA setup incomplete. CPU fallback available.", flush=True)
    python("-m", "pullticker.cards.sync")
    if args.full:
        python("-m", "scripts.fetch_inventory")
        for script in (
            "scripts.build_inventory",
            "pullticker.cards.library",
            "pullticker.cards.details",
            "pullticker.cards.prepare",
            "pullticker.cards.build_index",
            "pullticker.recognition.printcheck",
            "scripts.build_inventory",
        ):
            python("-m", script)
    print("Ready. Run " + ("start.cmd" if os.name == "nt" else "./start.sh"))


if __name__ == "__main__":
    main()
