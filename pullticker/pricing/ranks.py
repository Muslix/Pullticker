# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Generate a snapshot of listed English booster print PSA 10 estimates."""

import datetime
import json
import re
import sys
from collections import Counter

import requests

from pullticker.paths import DATA


def live_rankings(cards, prices, base_ranks, source):
    """Keep the original ranking until the new source covers as many cards."""
    totals = Counter(c["setKey"] for c in cards.values())

    ranks = {
        k: base_ranks[alias]
        for k, alias in [("sv03.5-en", "MEW"), ("sm3-en", "BUS")]
        if alias in base_ranks
    }
    groups = {}
    for key, quotes in prices.items():
        if key in cards and "PSA 10" in quotes:
            q = quotes["PSA 10"]
            groups.setdefault(cards[key]["setKey"], []).append(
                dict(id=key, usd=q["usd"], asOf=q["asOf"])
            )
    for k, items in groups.items():
        if k in ranks and len(items) < ranks[k]["coverage"]:
            continue
        ranks[k] = dict(
            top=sorted(items, key=lambda r: -r["usd"])[:10],
            url=source,
            coverage=len(items),
            total=totals[k],
            asOf=max(i["asOf"] for i in items),
        )
    return ranks


def build(code, slug, total):
    url = "https://tcgvolt.com/pokemon-cards/sets/" + slug
    if "--cache" in sys.argv:
        html = (DATA / ".cache" / (code.lower() + ".html")).read_text()
    else:
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        html = response.text
    data = html.replace(chr(92) + '"', '"')
    prices = {}
    for m in re.finditer(r'\{"id":"\d+","set_id":"\d+","name":', data):
        item = json.JSONDecoder().raw_decode(data[m.start() :])[0]
        num = item["number"]
        if not num or not num.isdigit() or not 1 <= int(num) <= total:
            continue
        name = item["original_name"]
        if item["stamp"] or not name.endswith("#" + num):
            continue
        reverse = "[Reverse Holo]" in name
        if "[" in name and not reverse:
            continue
        if item["is_variant"] and not reverse:
            continue
        usd = item["prices"]["psa10"]["raw"]
        if not usd or usd <= 0:
            continue
        card = ("BUS-" if code == "BUS" else "") + f"{int(num):03}"
        prices[card, reverse] = dict(id=card, reverse=reverse, usd=usd)
    if len(prices) < 10:
        raise ValueError("Zu wenige Werte")
    return dict(
        url=url,
        asOf=str(datetime.date.today()),
        coverage=len({x[0] for x in prices}),
        total=total,
        top=sorted(prices.values(), key=lambda x: -x["usd"])[:10],
    )


if __name__ == "__main__":
    ranks = {
        "BUS": build("BUS", "burning-shadows", 169),
        "MEW": build("MEW", "scarlet-violet-151", 207),
    }
    (DATA / ".local").mkdir(exist_ok=True, parents=True)
    (DATA / ".local/ranks.json").write_text(json.dumps(ranks, indent=2))
