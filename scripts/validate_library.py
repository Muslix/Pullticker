# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Loopback smoke test. Simulate a tilted card outside the two original sets."""

import os
import uuid
from collections import Counter

import cv2 as cv
import numpy as np
import requests

from pullticker.paths import DATA

base = "http://127.0.0.1:" + os.getenv("PULLTICKER_PORT", "8767")


def get(route):
    res = requests.get(base + route, timeout=12)
    res.raise_for_status()
    return res


def scan(card):
    image = cv.imdecode(np.frombuffer(get("/en/" + card + ".webp").content, "u1"), 1)
    h, w = image.shape[:2]
    H = cv.getPerspectiveTransform(
        np.float32([[0, 0], [w, 0], [w, h], [0, h]]),
        np.float32([[213, 95], [575, 56], [616, 563], [253, 600]]),
    )
    sample = cv.warpPerspective(image, H, (742, 720), borderValue=(71, 50, 45))
    cv.circle(sample, (220, 455), 64, (110, 130, 200), -1)
    jpeg = cv.imencode(".jpg", sample, [cv.IMWRITE_JPEG_QUALITY, 87])[1]
    result = requests.post(
        base + "/match",
        data=jpeg.tobytes(),
        headers={"Content-Type": "image/jpeg", "X-Player": str(uuid.uuid4()), "X-Video-Time": "12"},
        timeout=5,
    )
    result.raise_for_status()
    d = result.json()
    label = (d["card"] or {}).get("id")
    print(card, label, d["points"], d["ms"])
    return label


if __name__ == "__main__":
    catalog = get("/catalog.json").json()
    coverage = get("/coverage.json").json()
    assert len(catalog) == sum(s["loaded"] for s in coverage.values())
    print(
        "Karten",
        len(catalog),
        "Vollständig",
        sum(c["loaded"] == c["total"] for c in coverage.values()),
        "von",
        len(coverage),
    )
    print(
        "Sprachen",
        Counter(c["lang"] for c in catalog.values()),
        "Trends",
        sum(bool(c["price"]) for c in catalog.values()),
    )
    (DATA / "inventory/Hitpreise.csv").write_bytes(get("/hits.csv").content)
    for card in [
        "de-swsh7-215",
        "en-swsh7-215",
        "en-base1-4",
        "de-sm3-25",
        "de-sv03.5-199",
        "en-xy7-1",
        "de-xy7-1",
    ]:
        assert scan(card) == card
