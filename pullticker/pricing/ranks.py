# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Rank PSA 10 quotes from the locally refreshed price feed."""

from collections import Counter


def live_rankings(cards, prices, source):
    totals = Counter(c["setKey"] for c in cards.values())
    ranks = {}
    groups = {}
    for key, quotes in prices.items():
        if key in cards and "PSA 10" in quotes:
            q = quotes["PSA 10"]
            groups.setdefault(cards[key]["setKey"], []).append(
                dict(id=key, usd=q["usd"], asOf=q["asOf"])
            )
    for k, items in groups.items():
        ranks[k] = dict(
            top=sorted(items, key=lambda r: -r["usd"])[:10],
            url=source,
            coverage=len(items),
            total=totals[k],
            asOf=max(i["asOf"] for i in items),
        )
    return ranks
