# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import json
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from pullticker.cards.library import key, local, path, root, selection


def meta(r):
    return path(r).with_suffix(".json")


def get(r):
    dest = meta(r)
    if dest.exists():
        return True
    if not hasattr(local, "api"):
        local.api = requests.Session()
    for i in range(2):
        try:
            res = local.api.get(r[7], timeout=10)
            if res.status_code == 429:
                time.sleep(int(res.headers.get("Retry-After", "30")))
                continue
            res.raise_for_status()
            d = res.json()
            if d.get("id") != r[3]:
                return False
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(res.content)
            tmp.replace(dest)
            return True
        except (ValueError, requests.RequestException):
            time.sleep(0.4)
    return False


def run(cards):
    missing = []
    with ThreadPoolExecutor(7) as pool:
        for i, (r, ok) in enumerate(zip(cards, pool.map(get, cards)), 1):
            if not ok:
                missing.append(key(r))
            if i % 500 == 0 or i == len(cards):
                print(i, len(cards), len(missing), flush=True)
    (root / "missing-details.json").write_text(json.dumps(missing))


if __name__ == "__main__":
    run(selection())
