# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Resumable local import of verified card images from the inventory."""

import csv
import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np
import requests

from pullticker.paths import DATA

root = DATA / "library"


def rows(name):
    with open(DATA / "inventory" / (name + ".csv"), encoding="utf-8-sig") as f:
        yield from list(csv.reader(f, delimiter=";"))[1:]


def key(r):
    return r[0].lower() + "-" + r[3]


def path(r):
    if r[0] == "EN" and r[2] in ("sv03.5", "sm3"):
        return DATA / Path(
            "en/%03d.webp" % int(r[4]) if r[2] == "sv03.5" else "sm3/en/" + r[4] + ".webp"
        )
    return root / (hashlib.sha256(key(r).encode()).hexdigest()[:24] + ".webp")


def selection():
    complete = {
        (lang, r[0])
        for r in rows("Sets")
        for lang, i in [("EN", 13), ("DE", 8)]
        if r[i] == "Vollständig verlinkt"
    }
    return sorted(
        (r for r in rows("Karten") if (r[0], r[2]) in complete),
        key=lambda r: (r[2] not in ("sv03.5", "sm3"), r[2], r[0]),
    )


local = threading.local()


def download(r):
    p = path(r)
    if p.exists():
        return True
    if not hasattr(local, "session"):
        local.session = requests.Session()
    for i, ext in enumerate(["webp", "png", "webp"]):
        try:
            res = local.session.get(r[6] + "/high." + ext, timeout=12)
            if res.status_code == 429:
                time.sleep(int(res.headers.get("Retry-After", "30")))
                continue
            res.raise_for_status()
            img = cv.imdecode(np.frombuffer(res.content, np.uint8), 1)
            if img is None or min(img.shape[:2]) < 180:
                continue
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(
                res.content
                if ext == "webp"
                else cv.imencode(".webp", img, [cv.IMWRITE_WEBP_QUALITY, 90])[1].tobytes()
            )
            tmp.replace(p)
            return True
        except (requests.RequestException, ValueError, cv.error):
            if i:
                time.sleep(0.5)
    return False


def run(cards):
    missing = []
    with ThreadPoolExecutor(12) as pool:
        for i, (r, ok) in enumerate(zip(cards, pool.map(download, cards)), 1):
            if not ok:
                missing.append(key(r))
            if i % 500 == 0 or i == len(cards):
                print(i, len(cards), len(missing), flush=True)
    (root / "missing.json").write_text(json.dumps(missing))


if __name__ == "__main__":
    root.mkdir(exist_ok=True)
    run(selection())
