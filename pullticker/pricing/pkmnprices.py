# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Optional keyed source for German or English sales and graded populations."""

import re
import time
import unicodedata
from collections import defaultdict

API = "https://api.pkmnprices.com/v1/cards"
LANG = {"DE": "German", "EN": "English"}


def normalize(text):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", text).lower())


def identity(name, no, total, set_name):
    return normalize(name), str(no).lstrip("0"), str(total).lstrip("0"), normalize(set_name)


def mapping(cards, lang, rows):
    local = defaultdict(list)
    for c in cards.values():
        if c["lang"] == lang:
            local[identity(c["original"], c["number"], c["total"], c["setName"])].append(c["id"])
    matches = defaultdict(set)
    for row in rows:
        group = row["set"]
        if group.get("language", LANG[lang]) != LANG[lang]:
            continue
        keys = local.get(
            identity(row["name"], row["number"], row["total_set_number"], group["name"]), []
        )
        if len(keys) == 1:
            matches[keys[0]].add(int(row["id"]))
    return {k: ids.pop() for k, ids in matches.items() if len(ids) == 1}


def print_key(card, variant):
    allowed = {"Holofoil": "Holo", "Normal": "Normal", "Reverse Holofoil": "Reverse Holo"}
    label = allowed.get(variant)
    if label not in card["variants"]:
        return None
    if label == "Reverse Holo":
        return card["id"] + "#reverse"
    if label == next(iter(card["variants"])):
        return card["id"]


def ingest(db, card, variants, sales, record, tier):
    for v in variants:
        key = print_key(card, v.get("variant"))
        psa = v.get("graders", {}).get("PSA")
        if not key or not psa or not psa.get("total"):
            continue
        fields = {
            "psa_" + n: int(count)
            for n, count in psa["grades"].items()
            if n.replace(".", "").isdigit()
        }
        db["pop"][key] = dict(
            fields,
            psa_total=int(psa["total"]),
            psa_last_updated=(v.get("updated_at") or "")[:10],
            source="PkmnPrices",
        )
    for item in sales:
        key = print_key(card, item.get("variant"))
        if not key or item.get("attribution") != "exact" or item.get("grade_qualifier"):
            continue
        record(
            db["sales"],
            key,
            tier(item.get("grader"), item.get("grade")),
            item["sold_at"][:10],
            item["price"],
            "eBay",
            item["listing_url"],
            "PkmnPrices",
            item["currency"],
        )


def update(session, api_key, lang, db, cards, run, record, tier, save, priority):
    def get(path="", **params):
        time.sleep(0.6)
        with session.get(
            API + path,
            params=params,
            headers={"X-API-Key": api_key},
            allow_redirects=False,
            timeout=(6, 20),
        ) as r:
            r.raise_for_status()
            return r.json()

    def pages():
        cursor = None
        while True:
            page = get(language=LANG[lang], per_page=100, cursor=cursor)
            yield from page["data"]
            nxt = page["pagination"].get("next_cursor")
            if not nxt:
                break
            if nxt == cursor:
                raise ValueError("Unveränderter Katalogcursor")
            cursor = nxt

    def resolve():
        matches = mapping(cards, lang, pages())
        if not matches:
            raise ValueError("Keine passenden Karten im Katalog")
        db.setdefault("mappings", {})[lang] = matches

    if not run("pkmn:catalog:" + lang, resolve):
        return
    matches = db.get("mappings", {}).get(lang, {})
    completed = 0
    for key in sorted(
        matches,
        key=lambda k: (
            -priority.get(k, 0),
            db["checked"].get("pkmn:" + k, 0),
            not cards[k]["hit"] if k in cards else True,
        ),
    ):
        if key not in cards:
            continue

        def fetch():
            nonlocal completed
            card_id = matches[key]
            pop = get(f"/{card_id}/population")
            if int(pop["card_id"]) != card_id:
                raise ValueError("Abweichende Karten-ID")
            # Ask separately so common raw sales cannot hide a rare grade.
            sales = []
            for query in [
                {"graded": "false"},
                {"grader": "PSA", "grade": "9"},
                {"grader": "PSA", "grade": "10"},
            ]:
                sales.extend(
                    get(f"/{card_id}/listings/ebay", sort="date_desc", limit=20, **query)["data"]
                )
            ingest(db, cards[key], pop["variants"], sales, record, tier)
            completed += 1

        if not run("pkmn:" + key, fetch):
            break
        if completed >= 20:
            save()
            completed = 0
