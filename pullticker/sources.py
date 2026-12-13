# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Coordinates are fractions of the source frame, independent of resolution."""

import json
from pathlib import Path

import cv2 as cv

PROFILES = json.loads(Path(__file__).with_name("sources.json").read_text())


def bounds(roi):
    if isinstance(roi, str):
        roi = PROFILES[roi]
    x, y, w, h = (float(roi[k]) for k in ("x", "y", "width", "height"))
    if not (0 <= x < x + w <= 1.000001 and 0 <= y < y + h <= 1.000001):
        raise ValueError("Ausschnitt außerhalb des Bildes")
    return x, y, w, h


def crop(frame, roi):
    x, y, w, h = bounds(roi)
    height, width = frame.shape[:2]
    left, top = round(x * width), round(y * height)
    part = frame[top : top + round(h * height), left : left + round(w * width)]
    if not part.size:
        raise ValueError("Leerer Ausschnitt")
    return cv.resize(part, (742, 720))
