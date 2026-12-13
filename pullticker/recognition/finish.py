# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""MEW stamp and motion measurements with OpenCV and NumPy."""

from collections import OrderedDict, deque
from functools import lru_cache

import cv2 as cv
import numpy as np

from pullticker.images import read_image
from pullticker.paths import DATA

root = DATA / "calibration"


def load_templates(path):
    if not path.is_file():
        return None
    data = np.load(path, allow_pickle=False)
    if data.shape != (4, 13, 32) or data.dtype != np.uint8:
        raise ValueError("Ungültige Folienkalibrierung")
    return data


templates = load_templates(root / "mew.npy")


def score(chip):
    if templates is None:
        return None
    area = chip[27:60, 7:57]
    # Reject low contrast windows before measuring normalized correlation.
    mean, square = cv.integral2(area, sdepth=cv.CV_64F, sqdepth=cv.CV_64F)

    def average(a):
        return (a[13:, 32:] + a[:-13, :-32] - a[13:, :-32] - a[:-13, 32:]) / 416

    good = average(square) - average(mean) ** 2 >= 64
    scores = [
        max(0.0, float(cv.matchTemplate(area, t, cv.TM_CCOEFF_NORMED)[good].max(initial=0)))
        for t in templates
    ]
    normal, reverse = max(scores[::2]), max(scores[1::2])
    return reverse if reverse > normal else -normal


def finish(frame, matrix):
    if templates is None:
        return None
    m = matrix.copy()
    m[:, 2] += m[:, :2] @ np.array([0, 350])
    chip = cv.warpAffine(frame, m, (120, 85), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP)
    return round(score(chip), 3)


@lru_cache(maxsize=207)
def reference(path):
    return cv.resize(
        read_image(path),
        (120, 165),
        interpolation=cv.INTER_AREA,
    )


def tiles(image):
    regions = np.stack([image[y : y + 48, 12:108] for y in (18, 88)])
    return (regions.reshape(2, 6, 8, 12, 8, 3).sum((2, 4), dtype=np.int32) // 64).reshape(2, 72, 3)


@lru_cache(maxsize=207)
def reference_tiles(path):
    return tiles(reference(path))


def compare(first, last, ref):
    def visible(p):
        diff = p - ref
        b, g, r = p.transpose(2, 0, 1)
        skin = (
            (r > g + 16)
            & (g < b + 44)
            & (r > b + 20)
            & (b > 45)
            & (np.abs(diff[:, :, 2] - diff[:, :, 1]) > 14)
        )
        return (np.abs(diff).sum(2) < 130) & ~skin & (p.sum(2) > 50)

    good = visible(first) & visible(last)
    n = good.sum()
    if n < 68:
        return [-1, -1]
    delta = last - first
    delta -= np.partition(delta[good], n // 2, axis=0)[n // 2]
    good &= np.abs(delta).max(2) <= 35
    result = []
    for values, mask in zip(np.ptp(delta, axis=2), good):
        a = np.sort(values[mask])
        result.append(-1 if len(a) < 30 else int(a[len(a) * 7 // 10 : len(a) * 9 // 10].mean()))
    return result


def motion(a, b, path):
    return compare(tiles(a), tiles(b), reference_tiles(path))


# Per-player, short-lived observations. Do not mix tabs, seeks or different cards.
tracks = OrderedDict()


def track(key, t, path, frame, matrix):
    history = tracks.pop(key, deque(maxlen=7))
    if not path or (history and (history[-1][1] != path or not 0 < t - history[-1][0] < 0.35)):
        history.clear()
    if not path:
        return None
    m = matrix.copy()
    m[:, :2] *= 2.5
    aligned = cv.warpAffine(frame, m, (120, 165), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP)
    history.append((t, path, tiles(aligned)))
    tracks[key] = history
    if len(tracks) > 12:
        tracks.popitem(last=False)
    pairs = []
    for i, (start, _, first) in enumerate(history):
        for end, _, last in list(history)[i + 1 :]:
            if 0.075 <= end - start <= 0.48:
                art, body = compare(first, last, reference_tiles(path))
                if min(art, body) >= 0:
                    pairs.append((art, body))
    # Require more than a single pair. Suppress isolated occlusions.
    if len(pairs) < 3:
        return dict(frames=len(history), region=None)
    art, body = np.percentile(pairs, 75, axis=0).round().astype(int).tolist()
    region = None
    if art >= 6 and art >= body + 3:
        region = "Motiv"
    elif body >= 8 and body >= art + 5:
        region = "Textfeld"
    return dict(frames=len(history), region=region, art=art, body=body)
