# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
from concurrent.futures import ThreadPoolExecutor

import cv2 as cv
import numpy as np

from pullticker.cards.library import path, root, selection
from pullticker.images import read_image

cv.setNumThreads(1)


def file(r):
    return root / (path(r).stem + ("-" + r[2] if r[2] in ["sv03.5", "sm3"] else "") + ".npy")


def extract(r):
    dest = file(r)
    if dest.exists() or not path(r).exists():
        return
    img = cv.resize(read_image(path(r), 0), (300, 413), interpolation=cv.INTER_AREA)
    pts, d = cv.SIFT_create(nfeatures=370, contrastThreshold=0.025).detectAndCompute(img, None)
    if d is None:
        return
    pts = np.float32([p.pt for p in pts])
    desc = np.sqrt(d / (d.sum(1, keepdims=True) + 1e-8))
    # Store fixed-point coordinates and quantised RootSIFT in a single array.
    a = np.hstack(
        [
            (pts * 64).round().astype("<u2").view("u1"),
            np.clip(desc * 512, 0, 255).round().astype("u1"),
        ]
    )
    tmp = dest.with_suffix(".partial")
    with tmp.open("wb") as f:
        np.save(f, a)
    tmp.replace(dest)


def run(cards):
    pending = [r for r in cards if not file(r).exists() and path(r).exists()]
    print("Preparing", len(pending), "references", flush=True)
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(extract, pending))


if __name__ == "__main__":
    run(selection())
