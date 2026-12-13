# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Look for elongated, diagonal spectral reflections outside the printed artwork."""

from functools import lru_cache

import cv2 as cv
import numpy as np

from pullticker.images import read_image


@lru_cache(maxsize=169)
def reference(path):
    return cv.resize(read_image(path), (180, 248), interpolation=cv.INTER_AREA).astype(np.float32)


def spectral(frame, matrix, path):
    m = matrix.copy()
    m[:, :2] /= 0.6
    aligned = cv.warpAffine(frame, m, (180, 248), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP)
    # Text box only. Compare blue-red shift against the same printed design.
    y, x = slice(126, 211), slice(12, 168)
    color = aligned[y, x].astype(np.float32)
    ref = reference(path)[y, x]
    blue = color[:, :, 0] - color[:, :, 2]
    shift = blue - (ref[:, :, 0] - ref[:, :, 2])
    blue_lift = shift - cv.GaussianBlur(shift, (0, 0), 9)
    mask = ((blue_lift > 17) & (blue > 10) & (color[:, :, 0] > 110) & (shift > 21)).astype(np.uint8)
    mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    # Require collinear support, not just a bright spot or a coloured finger.
    lines = cv.HoughLinesP(mask, 1, np.pi / 90, threshold=15, minLineLength=25, maxLineGap=5)
    longest = 0
    if lines is not None:
        for x1, y1, x2, y2 in lines.reshape(-1, 4):
            if 0.45 * (x2 - x1) < y1 - y2 < 2.1 * (x2 - x1):
                longest = max(longest, int(np.hypot(x2 - x1, y2 - y1)))
    return longest
