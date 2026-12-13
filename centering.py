# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Front-side border measurements and capture diagnostics, not a condition grade."""

from functools import lru_cache

import cv2 as cv
import numpy as np

from fusion import retain

paths = {}
SIDES = ("left", "right", "top", "bottom")


@lru_cache(maxsize=64)
def reference(num):
    path = (
        str(paths[num])
        if num in paths
        else f"sm3/en/{num - 1000}.webp"
        if num > 1000
        else f"en/{num:03}.webp"
    )
    return cv.resize(cv.imread(path, 0), (300, 413), interpolation=cv.INTER_AREA)


def patch_support(image, num):
    """Check correspondence to the printed design, allowing local misregistration."""
    ref = reference(num)
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    good = total = 0
    for y in range(32, 395, 58):
        for x in range(32, 290, 47):
            part = ref[y - 14 : y + 14, x - 14 : x + 14]
            if cv.meanStdDev(part)[1].item() < 10:
                continue
            zone = gray[y - 7 : y + 55, x - 7 : x + 55]
            match = cv.matchTemplate(zone, part, cv.TM_CCOEFF_NORMED)
            good += int(match.max() > 0.48)
            total += 1
    return round(good * 100 / max(1, total))


def border(strip, gx, yellow=False):
    # Work in the same orientation for all four edges, going outside -> inside.
    # Grey/coloured frame on MEW, black inner keyline on the older GX cards.
    raw = strip[43:-43]
    raw = raw[: len(raw) // 12 * 12].reshape(12, -1, 34, 3)
    p = np.median(raw, axis=1).astype(np.float32)
    d = np.max(np.abs(p[:, 2:] - p[:, :-2]), axis=2)
    light = p.mean(axis=2)
    widths = []
    for i, profile in enumerate(d):
        if gx:
            inner = 13 + np.argmin(light[i, 13:21])
            if light[i, inner] > 135 or light[i, inner + 4] < light[i, inner] + 20:
                continue
            # Locate the dark frame's outer flank, not its middle.
            inner = (
                inner - 3 + np.argmax(light[i, inner - 3 : inner] - light[i, inner - 1 : inner + 2])
            )
            outer = 2 + np.argmax(profile[2 : inner - 1])
            if light[i, outer + 2 : inner + 1].mean() < light[i, inner + 2] + 24:
                continue
        else:
            pos = 17 if yellow else 24
            inner = pos + np.argmax(profile[pos : pos + 7])
            start = 2 if yellow else 6
            outer = start + np.argmax(profile[start : inner - 4])
        width = inner - outer
        if not (2 if gx else 5) <= width <= (16 if gx else 20):
            continue
        if profile[outer] < 23 or profile[inner] < 17:
            continue
        if width >= 6 and np.median(profile[outer + 2 : inner - 1]) > 0.72 * min(
            profile[outer], profile[inner]
        ):
            continue
        widths.append((i, width, outer, inner))
    if len(widths) < 5:
        return None
    samples = np.asarray(widths)
    w = np.median(samples[:, 1])
    agree = samples[np.abs(samples[:, 1] - w) <= 1.5]
    if len(agree) < 5 or np.ptp(agree[:, 0]) < 6 or len(agree) < 0.65 * len(samples):
        return None
    return [float(np.median(agree[:, j])) for j in (1, 2, 3)]


def measure(
    frame, matrix, points, gx=False, projective=None, num=None, preview=False, capture=None
):
    height, width = frame.shape[:2]
    scale = np.diag([width / 556, height / 540, 1.0])
    transform = scale @ (projective if projective is not None else np.vstack([matrix, [0, 0, 1]]))
    ends = cv.perspectiveTransform(np.float32([[[0, 206], [300, 206]]]), transform)[0]
    size = round(float(np.linalg.norm(ends[1] - ends[0])))
    out = dict(width=size, points=points, version=2, perspective=projective is not None)
    if size < 205 or points < 26:
        return dict(out, reason="Zu klein oder zu wenig Bildpunkte")
    transform = transform @ np.float64([[1, 0, -16], [0, 1, -16], [0, 0, 1]])
    im = cv.warpPerspective(
        frame, transform, (332, 445), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
    )
    inside = im[44:-44, 44:-44]
    gray = cv.cvtColor(inside, cv.COLOR_BGR2GRAY)
    sharp = round(float(cv.Laplacian(gray, cv.CV_32F).var()))
    glare = round(100 * float((np.min(inside, axis=2) > 246).mean()), 1)
    support = patch_support(im, num) if num else 100
    out.update(sharpness=sharp, glare=glare, support=support)
    if sharp < 28:
        return dict(out, reason="Bild zu unscharf")
    if support < 50:
        return dict(out, reason="Motiv nur teilweise sichtbar")
    if glare > 14:
        return dict(out, reason="Zu viele überstrahlte Flächen")
    strips = [
        im[:, :34],
        im[:, ::-1][:, :34],
        im[:34].transpose(1, 0, 2),
        im[::-1][:34].transpose(1, 0, 2),
    ]
    out["guides"] = {}
    for name, strip in zip(SIDES, strips):
        bounds = border(
            strip,
            gx,
            (isinstance(num, int) and 1000 < num <= 1128)
            or (
                isinstance(num, str)
                and num.startswith("de-sm3-")
                and num.split("-")[-1].isdigit()
                and int(num.split("-")[-1]) <= 128
            ),
        )
        if bounds is None:
            continue
        thickness, outer, inner = bounds
        # A boundary of the video crop must never become a card edge.
        if (strip[:, int(outer) - 1 : int(outer) + 1].max(axis=2) == 0).mean() > 0.15:
            continue
        out[name] = thickness
        out["guides"][name] = [outer + 1, inner + 1]
    for a, b in [("left", "right"), ("top", "bottom")]:
        if a in out and b in out:
            combined = out[a] + out[b]
            if not ((9 <= combined <= 21) if gx else (17 <= combined <= 30)):
                for key in (a, b):
                    del out[key], out["guides"][key]
    sides = len(out["guides"])
    if sides < 4:
        out["reason"] = "Ränder teilweise verdeckt oder kontrastarm"
    if preview:
        out["rank"] = round(
            sides * 12 + support * 0.6 + min(sharp, 450) / 20 + min(size, 400) / 20 - glare * 2
        )
        if capture:
            full = cv.warpPerspective(
                frame,
                transform @ np.diag([2 / 3, 2 / 3, 1]),
                (498, 668),
                flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP,
            )
            out["token"] = retain(full, capture[0], num, capture[1])
    return out
