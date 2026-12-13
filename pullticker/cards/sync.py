# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import requests

from pullticker.images import read_image, write_image
from pullticker.paths import DATA

local = threading.local()


def fetch(url, path, refresh=False):
    if path.exists() and not refresh:
        return
    for wait in (1, 3, 6):
        try:
            if not hasattr(local, "client"):
                local.client = requests.Session()
            r = local.client.get(url, timeout=15)
            if r.status_code == 429:
                delay = r.headers.get("Retry-After", "30")
                time.sleep(int(delay) if delay.isdigit() else 30)
                continue
            if r.status_code == 404 and path.suffix == ".webp":
                break
            r.raise_for_status()
            if path.suffix == ".json":
                r.json()
            elif cv2.imdecode(np.frombuffer(r.content, np.uint8), 0) is None:
                raise ValueError(url)
            temp = path.with_suffix(path.suffix + ".tmp")
            temp.write_bytes(r.content)
            temp.replace(path)
            return
        except (requests.RequestException, ValueError):
            time.sleep(wait)
    if path.suffix != ".webp":  # A PNG fallback follows a failed WebP request.
        print("Fehlt", path)


def sync(directory, sid):
    api = "https://api.tcgdex.net/v2/"
    directory.mkdir(exist_ok=True, parents=True)
    for lang in ("de", "en"):
        file = directory / (lang + ".json")
        fetch(api + lang + "/sets/" + sid, file)
        if not file.is_file():
            raise RuntimeError(f"{sid}: {file.name} fehlt. Setup erneut ausführen.")
    images = directory / "en"
    images.mkdir(exist_ok=True)

    def load(card):
        file = images / card["localId"]
        image = card.get("image") or "https://assets.tcgdex.net/en/sm/sm3/" + card["localId"]
        fetch(image + "/high.webp", file.with_suffix(".webp"))
        if not file.with_suffix(".webp").exists():
            png = file.with_suffix(".png")
            fetch(image + "/high.png", png)
            if png.exists():
                write_image(file.with_suffix(".webp"), read_image(png))
        price = file.with_suffix(".json")
        fetch(
            api + "en/cards/" + card["id"],
            price,
            price.exists() and time.time() - price.stat().st_mtime > 7 * 86400,
        )

    cards = json.loads((directory / "en.json").read_bytes())["cards"]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(load, cards))
    missing = [
        c["localId"]
        for c in cards
        if not all((images / (c["localId"] + ext)).is_file() for ext in (".webp", ".json"))
    ]
    if missing:
        raise RuntimeError(f"{sid}: {len(missing)} unvollständig. Setup erneut ausführen.")
    print(sid, len(cards), flush=True)


if __name__ == "__main__":
    sync(DATA, "sv03.5")
    sync(DATA / "sm3", "sm3")
