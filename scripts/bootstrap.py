# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Shared setup inside the project venv on Linux, WSL2 and Windows."""

import argparse
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile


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


def extend_catalogue(requested):
    from pullticker.cards import build_index, details, library, prepare
    from pullticker.recognition import printcheck

    try:
        cards = library.selection(requested)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    print("Indexing", len(cards), "cards", flush=True)
    library.run(cards)
    details.run(cards)
    prepare.run(cards)
    ready = [r for r in cards if prepare.file(r).is_file()]
    if len(ready) != len(cards):
        print(f"Warning: {len(cards) - len(ready)} references missing. Retry setup.", flush=True)
        available = {(r[0], r[2]) for r in ready}
        missing = {(r[0], r[2]) for r in cards} - available
        if not ready or (
            requested and any(sid + "-" + lang.lower() in requested for lang, sid in missing)
        ):
            raise SystemExit("No usable images for a requested set. Previous index kept.")
    build_index.build(ready)
    printcheck.build()
    python("-m", "scripts.build_inventory")


def refresh_inventory():
    print("Loading set list ...", flush=True)
    python("-m", "scripts.fetch_inventory")
    python("-m", "scripts.build_inventory")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true")
    mode.add_argument("--list-sets", action="store_true", help="List available set IDs")
    mode.add_argument(
        "--sets",
        nargs="+",
        metavar="ID",
        help="Add sets, e.g. sv03.5-de sm3-de, or a language (de/en)",
    )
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
    if args.list_sets:
        # Listing available downloads must not replace the live index's metadata.
        with tempfile.TemporaryDirectory() as folder:
            os.environ["PULLTICKER_DATA"] = folder
            refresh_inventory()
            from pullticker.cards.library import available_sets

            for code, (name, count) in sorted(available_sets().items()):
                print(f"{code:20} {count:4}  {name}")
        return
    if args.full or args.sets:
        refresh_inventory()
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
    if args.full or args.sets:
        extend_catalogue(args.sets)
    print("Ready. Run " + ("start.cmd" if os.name == "nt" else "./start.sh"))


if __name__ == "__main__":
    main()
