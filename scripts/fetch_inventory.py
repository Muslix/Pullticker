# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import json
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from pullticker.paths import DATA


def download(pair):
    lang, part = pair
    path = DATA / "inventory/cache" / (lang + "_" + part.replace("/", "_") + ".json")
    for wait in (1, 4, 8):
        try:
            r = requests.get(f"https://api.tcgdex.net/v2/{lang}/{part}", timeout=20)
            r.raise_for_status()
            r.json()
            path.write_bytes(r.content)
            return
        except (requests.RequestException, ValueError):
            time.sleep(wait)
    raise RuntimeError(pair)


if __name__ == "__main__":
    (DATA / "inventory/cache").mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        list(
            pool.map(
                download, [(lang, p) for lang in ["en", "de"] for p in ["sets", "cards", "series"]]
            )
        )
        list(
            pool.map(
                download,
                [
                    (lang, "series/" + s["id"])
                    for lang in ["en", "de"]
                    for s in json.loads(
                        (DATA / "inventory/cache" / (lang + "_series.json")).read_text()
                    )
                ],
            )
        )
