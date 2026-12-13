# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Update an explicitly matched English card from PokeTrace's sold listings."""

import argparse
import json
import os
import time
from pathlib import Path
from uuid import UUID

import requests

from pullticker.paths import DATA


def select(rows):
    by_grade = {}
    for r in rows:
        if (
            not r.get("soldAt")
            or r.get("anomalyFlag")
            or r.get("currency") != "USD"
            or not r.get("price")
        ):
            continue
        if r.get("grader") == "PSA" and str(r.get("grade")) in ("9", "10"):
            tier = "PSA " + str(r["grade"])
        elif not r.get("grader") and not r.get("grade") and r.get("condition"):
            tier = "Ungraded"
        else:
            continue
        if r["soldAt"] > by_grade.get(tier, {}).get("date", ""):
            by_grade[tier] = dict(
                date=r["soldAt"],
                usd=r["price"],
                url=r.get("listingUrl"),
                market="eBay",
                source="PokeTrace",
                condition=r.get("condition"),
            )
    return by_grade


def update(db, number, card, headers):
    rows = []
    for params in [{}, {"grader": "PSA", "grade": 9}, {"grader": "PSA", "grade": 10}]:
        res = requests.get(
            f"https://api.poketrace.com/v2/cards/{UUID(card)}/listings",
            params=dict(params, sort="sold_at_desc", limit=20),
            headers=headers,
            timeout=12,
        )
        res.raise_for_status()
        rows.extend(res.json()["data"])
        time.sleep(1.1)
    target = DATA / ".local/sales.json"
    old = db.setdefault(number, {})
    for tier, row in select(rows).items():
        if row["date"] > old.get(tier, {}).get("date", ""):
            old[tier] = row
    target.with_suffix(".tmp").write_text(json.dumps(db, indent=2))
    target.with_suffix(".tmp").replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("number", nargs="?", help="199 oder BUS-025")
    parser.add_argument("card", nargs="?", help="PokeTrace UUID der englischen Karte")
    parser.add_argument(
        "--mapping", type=Path, help="JSON mit Kartenschlüssel und zugehöriger PokeTrace UUID"
    )
    args = parser.parse_args()
    if not args.mapping and not (args.number and args.card):
        parser.error("Kartenschlüssel und UUID oder --mapping erforderlich")
    pairs = json.loads(args.mapping.read_text()) if args.mapping else {args.number: args.card}
    target = DATA / ".local/sales.json"
    target.parent.mkdir(exist_ok=True, parents=True)
    db = json.loads(target.read_text()) if target.exists() else {}
    if not os.environ.get("POKETRACE_API_KEY"):
        parser.error("POKETRACE_API_KEY fehlt")
    manifest = DATA / "library/cards.json"
    indexed = set(json.loads(manifest.read_text())) if manifest.exists() else set()
    for key, card in pairs.items():
        if key.startswith(("en-", "de-")):
            if key not in indexed:
                parser.error("Karte fehlt im Suchindex")
            if key.startswith("en-sm3-"):
                key = "BUS-" + key.split("-")[-1].zfill(3)
            elif key.startswith("en-sv03.5-"):
                key = key.split("-")[-1].zfill(3)
            update(db, key, card, {"X-API-Key": os.environ["POKETRACE_API_KEY"]})
            continue
        bus = key.startswith("BUS-")
        num = int(key.removeprefix("BUS-"))
        if not 1 <= num <= (169 if bus else 207):
            parser.error("Ungültige Kartennummer")
        number = ("BUS-" if bus else "") + f"{num:03}"
        update(db, number, card, {"X-API-Key": os.environ["POKETRACE_API_KEY"]})
