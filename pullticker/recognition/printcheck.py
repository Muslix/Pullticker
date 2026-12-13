# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Template matching on rectified print. No learned detector or OCR service."""

import json
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import cv2 as cv
import numpy as np

from pullticker.cards.library import key, path, root, selection
from pullticker.images import read_image


# Coordinates in 600 x 826 reference space. Number crops exclude the denominator.
def layout(era, lang, sid):
    if "p" in sid or sid.endswith("b"):
        return
    if era == "sv":
        return (55, 774, 40, 25), (98, 783, 32, 17)
    if era == "swsh":
        return (36, 771, 28, 30), (92, 782, 30, 18)
    if era == "sm":
        if lang == "DE":
            return (39, 769, 23, 20), (68, 771, 26, 17)
        return (26, 781, 25, 20), (58, 783, 27, 17)
    if era == "xy" and lang == "EN":
        return (538, 769, 26, 26), (473, 780, 27, 17)


def band(im):
    return cv.GaussianBlur(im, (3, 3), 0.65).astype("f") - cv.GaussianBlur(
        im, (11, 11), 2.5
    ).astype("f")


def unit(a):
    a = a.astype("f").reshape(len(a), -1)
    a -= a.mean(1, keepdims=True)
    return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)


def build():
    cv.setNumThreads(1)
    manifest = set(json.loads((root / "cards.json").read_text()))
    cards = [
        r for r in selection() if key(r) in manifest and r[4].isdigit() and layout(r[1], r[0], r[2])
    ]

    def crop(r):
        gray = read_image(path(r), 0)
        # Match the softness of the stream even on sharp reference scans.
        tiny = cv.resize(gray, (300, 413), interpolation=cv.INTER_AREA)
        footer = band(cv.resize(tiny[367:], (600, 92)))
        return [
            footer[y - 734 : y - 734 + h, x : x + w].copy()
            for x, y, w, h in layout(r[1], r[0], r[2])
        ]

    groups = {}
    with ThreadPoolExecutor(6) as pool:
        for r, (logo, num) in zip(cards, pool.map(crop, cards)):
            groups.setdefault((r[0], r[2]), []).append((r, logo, num))
    dest = root / "printing"
    dest.mkdir(exist_ok=True)
    for (lang, sid), items in groups.items():
        rows, logos, numbers = zip(*items)
        filename = dest / (lang + "-" + sid + ".npz")
        with filename.with_suffix(".tmp").open("wb") as f:
            np.savez(f, labels=[r[4] for r in rows], era=rows[0][1], logos=logos, numbers=numbers)
        filename.with_suffix(".tmp").replace(filename)
    print(len(cards), "number templates", len(groups), "set/language groups")


@lru_cache(maxsize=12)
def templates(lang, sid):
    p = root / "printing" / (lang + "-" + sid + ".npz")
    if not p.exists():
        return
    with np.load(p) as data:
        labels = data["labels"].tolist()
        zones = layout(str(data["era"]), lang, sid)
        nums = data["numbers"]
        return labels, zones, data["logos"], nums, unit(nums)


if __name__ == "__main__":
    build()


def locate(im, expected, x, y, radius):
    h, w = expected.shape
    patch = im[y - radius : y + h + radius, x - radius : x + w + radius]
    if patch.shape != (h + radius * 2, w + radius * 2) or expected.std() < 3:
        return 0, 0, 0
    _, score, _, (u, v) = cv.minMaxLoc(cv.matchTemplate(patch, expected, cv.TM_CCOEFF_NORMED))
    return score, u - radius, v - radius


def read_number(footer, bank, idx):
    # Register on the independent set symbol, then compare a small grid of
    # subregions with ALL number templates in the same language and set.
    labels, (logo, number), logos, numbers, alphabet = bank
    x, y, w, h = logo
    score, dx, dy = locate(footer, logos[idx], x, y - 734, 14)
    out = {"symbol": round(score, 3)}
    if score < 0.44:
        return out
    x, y, w, h = number
    x += dx
    y += dy - 734
    area = footer[y - 3 : y + h + 3, x - 3 : x + w + 3]
    if area.shape != (h + 6, w + 6) or area.std() < 4:
        return out
    crops = np.lib.stride_tricks.sliding_window_view(area, (h, w)).reshape(49, h * w)
    scores = (unit(crops) @ alphabet.T).max(0)
    top = scores.argmax()
    gap = float(scores[top] - np.partition(scores, -2)[-2]) if len(scores) > 1 else 0
    out.update(
        read=labels[top],
        strength=round(float(scores[top]), 3),
        margin=round(gap, 3),
        expected=round(float(scores[idx]), 3),
    )
    return out


def verify(original, card, result, ref):
    count, num, matrix, h = result
    if count < 20:
        return {}
    scale = np.diag([original.shape[1] / 556, original.shape[0] / 540, 1.0])
    transform = scale @ (h if h is not None else np.vstack([matrix, [0, 0, 1]]))
    flags = cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
    gray = cv.cvtColor(original, cv.COLOR_BGR2GRAY)
    header = cv.warpPerspective(gray, transform, (230, 58), flags=flags)
    title, _, _ = locate(band(header), band(ref[:58, :230])[14:48, 52:184], 52, 14, 7)
    out = {"title": round(title, 3)}
    out.update(
        footer_reading(gray, transform, card.get("lang", "EN"), card["code"], card["number"])
    )
    return out


def footer_reading(gray, transform, lang, sid, label):
    """Compare set symbol and collector number in the registered card footer."""
    bank = templates(lang, sid)
    if not bank:
        return {}
    flags = cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
    try:
        idx = next(i for i, s in enumerate(bank[0]) if int(s) == int(label))
    except (StopIteration, ValueError):
        return {}
    foot = transform @ np.float64([[0.5, 0, 0], [0, 0.5, 367], [0, 0, 1]])
    x = bank[1][0][0]
    # Keep background outside the image from becoming a matching character.
    corner = np.float32([[[min(x, bank[1][1][0]) - 5, 25], [max(x + 42, bank[1][1][0] + 35), 70]]])
    pos = cv.perspectiveTransform(corner, foot)[0]
    if not ((pos >= 0).all() and (pos < [gray.shape[1], gray.shape[0]]).all()):
        return {}
    footer = cv.warpPerspective(gray, foot, (600, 92), flags=flags)
    return read_number(band(footer), bank, idx)
