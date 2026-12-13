# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""One catalogue for both matchers. Preserve the public IDs of old ledgers."""

import json

from pullticker.cards.library import key, path, root, rows, selection
from pullticker.paths import DATA


def number(r):
    if r[0] == "EN" and r[2] in ("sv03.5", "sm3"):
        return int(r[4]) + (1000 if r[2] == "sm3" else 0)
    return key(r)


def player_id(n):
    if isinstance(n, int):
        return f"BUS-{n - 1000:03}" if n > 1000 else f"{n:03}"
    return n


def hit(card):
    rarity = (card["rarity"] or "").lower()
    name = card["original"]
    n = card["number"]
    return bool(
        card["gx"]
        or name.endswith((" ex", "-ex", " EX", "-EX"))
        or (n.isdigit() and card["total"] and int(n) > card["total"])
        or (card["price"] or 0) >= 10
        or any(
            w in rarity
            for w in (
                "ultra",
                "illustration",
                "secret",
                "hyper",
                "double rare",
                "doppelselten",
                "versteckt",
                "prime",
                "legend",
            )
        )
    )


def priced(card, cm):
    c = card.copy()
    variants = card["variants"].copy()
    for variant, old in variants.items():
        field = (
            "trend-holo"
            if variant == "Reverse Holo" or (variant == "Holo" and "Normal" in variants)
            else "trend"
        )
        variants[variant] = cm.get(field) or old
    c.update(
        variants=variants,
        price=next(iter(variants.values())),
        avg=cm.get("avg30") or card.get("avg"),
        reverseAvg=cm.get("avg30-holo") or card.get("reverseAvg"),
        date=cm.get("updated", "")[:10],
    )
    c["hit"] = hit(c)
    return c


def make_card(r, data, info, translated):
    lang, era, sid, cid, no, name = r[:6]
    cm = (data.get("pricing") or {}).get("cardmarket") or {}
    v = data.get("variants") or {}
    variants = {
        label: None for field, label in (("normal", "Normal"), ("holo", "Holo")) if v.get(field)
    }
    if not variants:
        variants["Unbestimmt"] = None
    if v.get("reverse"):
        variants["Reverse Holo"] = None
    other = data.get("thirdParty") or {}
    tcg = other.get("tcgplayer")
    if not tcg:
        for variant in data.get("variants_detailed", []):
            ext = variant.get("thirdParty") or {}
            if ext.get("tcgplayer") and (
                not cm.get("idProduct") or cm["idProduct"] == ext.get("cardmarket")
            ):
                tcg = ext["tcgplayer"]
                break
    c = dict(
        id=player_id(number(r)),
        code=sid,
        setKey=sid + "-" + lang.lower(),
        lang=lang,
        setName=info["name"],
        number=str(no),
        total=info["cardCount"]["official"],
        name=translated or name,
        original=name,
        rarity=data.get("rarity") or "Seltenheit offen",
        artist=data.get("illustrator"),
        gx=name.endswith((" GX", "-GX")),
        variants=variants,
        cmId=cm.get("idProduct") or other.get("cardmarket"),
        tcgId=str(tcg) if lang == "EN" and tcg else None,
        energyProof=era in ("sm", "sv", "swsh")
        and data.get("energyType") in ("Basis", "Normal")
        and data.get("category") in ("Energy", "Energie")
        and str(no).isdigit()
        and int(no) > (info["cardCount"]["official"] or 9999),
    )
    return priced(c, cm)


def index_rows():
    available = {key(r): r for r in selection()}
    return [available[k] for k in json.loads((root / "cards.json").read_text())]


def local_rows():
    for directory, sid, era in [(DATA, "sv03.5", "sv"), (DATA / "sm3", "sm3", "sm")]:
        names = {
            str(int(c["localId"])): c["name"]
            for c in json.loads((directory / "de.json").read_text())["cards"]
        }
        for f in (directory / "en").glob("*.json"):
            c = json.loads(f.read_bytes())
            r = ["EN", era, sid, c["id"], c["localId"], c["name"]]
            yield r, c, c["set"], names.get(str(int(r[4])))


def global_rows(refs):
    names = {r[3]: r[5] for r in rows("Karten") if r[0] == "DE"}
    sets = {
        (lang.upper(), s["id"]): s
        for lang in ("de", "en")
        for s in json.loads((DATA / "inventory/cache" / (lang + "_sets.json")).read_text())
    }
    for r in refs:
        file = path(r).with_suffix(".json")
        c = json.loads(file.read_bytes()) if file.exists() else {}
        yield r, c, sets[r[0], r[2]], names.get(r[3])


def load(refs=None):
    cards = {}
    coverage = {}
    for r, c, info, translated in local_rows() if refs is None else global_rows(refs):
        card = make_card(r, c, info, translated)
        cards[card["id"]] = card
        row = coverage.setdefault(
            card["setKey"],
            dict(name=info["name"] + " · " + r[0], loaded=0, total=info["cardCount"]["total"]),
        )
        row["loaded"] += 1
    return cards, coverage
