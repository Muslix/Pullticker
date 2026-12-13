# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Validate and merge Cardmarket, PokeInvest and local price records."""

import csv
import math
import re
from datetime import date, datetime, timezone

from pullticker.pricing.pkmnprices import normalize

PI = "https://www.pokeinvest.io"


def amount(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x > 0 else None


def valid_day(value):
    try:
        day = date.fromisoformat(value)
        return (
            day.isoformat()
            if date(1996, 1, 1) <= day <= datetime.now(timezone.utc).date()
            else None
        )
    except (ValueError, TypeError):
        return None


def tier(grader, grade):
    if not grader and not grade:
        return "Ungraded"
    if grader == "PSA" and re.fullmatch(r"(?:[1-9](?:\.5)?|10)", str(grade)):
        return "PSA " + str(grade)


def record(db, key, level, day, usd, market, url, source="PokeInvest", currency="USD"):
    day = valid_day(day)
    price = amount(usd)
    if not (key and level and day and price and currency in ("USD", "EUR")):
        return
    old = db.setdefault(key, {})
    # Never replace an actual sale with a quote, an older record or a tie.
    if day > old.get(level, {}).get("date", "")[:10]:
        old[level] = dict(
            date=day,
            market=market or source,
            source=source,
            currency=currency,
            url=url if str(url).startswith("https://") else PI if source == "PokeInvest" else None,
        )
        old[level][currency.lower()] = price


def matching(card, item):
    """TCGplayer product alone can describe several languages and prints."""
    if card["lang"] != "EN" or not card["tcgId"] or str(item.get("tcgplayer_id")) != card["tcgId"]:
        return False
    if not isinstance(item.get("language", "english"), str):
        raise ValueError("Ungültige Produktsprache")
    if item.get("language", "english").lower() != "english":
        return False
    if any(
        str(item.get(k, "")).lower() == "true"
        for k in ("reverse_holo", "shadowless", "first_edition")
    ):
        return False
    if item.get("printing"):
        return False
    if not isinstance(item.get("name"), str):
        raise ValueError("Ungültiger Produktname")
    name, separator, no = item["name"].rpartition("#")
    if not separator:
        name, no = item.get("name", ""), item.get("number", "")
    no = str(no).split("/")[0].strip()
    if not no or no.lstrip("0") != card["number"].lstrip("0") or "[" in name:
        return False
    if any(
        x in (item.get("set_name") or "").lower()
        for x in ("japanese", "korean", "chinese", "german")
    ):
        return False
    return normalize(name) == normalize(card["original"])


def import_one(db, card, data):
    if data.get("currency") != "USD" or not matching(card, data):
        raise ValueError("Produkt, Druck oder Währung weicht ab")
    if not isinstance(data.get("graded"), list) or "ungraded" not in data:
        raise ValueError("Unvollständige Preisantwort")
    key = card["id"]
    url = data.get("page_url") or PI
    if not url.startswith(PI + "/"):
        url = PI
    for row in [data["ungraded"] or {}, *data["graded"]]:
        level = tier(row.get("grader"), row.get("grade"))
        if not level:
            continue
        sale = row.get("newest_sale") or {}
        record(db["sales"], key, level, sale.get("date"), sale.get("usd"), "PokeInvest", url)
        value = amount(row.get("median_usd"))
        if value:
            db["prices"].setdefault(key, {})[level] = dict(
                usd=value, basis=row.get("basis"), url=url, asOf=date.today().isoformat()
            )
    pop = data.get("population") or {}
    if pop.get("psa_total") is not None:
        db["pop"][key] = {k: v for k, v in pop.items() if k.startswith("psa_") and v is not None}


def import_bulk(db, by_product, lines, kind):
    rows = csv.DictReader(lines)
    required = {"tcgplayer_id", "name"} | (
        {"sale_date", "price_usd", "currency", "grader", "grade"}
        if kind == "sales"
        else {"number", "language", "psa_9_price", "psa_10_price", "total_pop"}
    )
    if not required.issubset(rows.fieldnames or []):
        raise ValueError("Unbekannter CSV-Kopf")
    count = 0
    today = date.today().isoformat()
    for item in rows:
        card = by_product.get(item["tcgplayer_id"])
        if not card or not matching(card, item):
            continue
        key = card["id"]
        count += 1
        if kind == "sales":
            if item["currency"] == "USD":
                record(
                    db["sales"],
                    key,
                    tier(item["grader"], item["grade"]),
                    item["sale_date"],
                    item["price_usd"],
                    item.get("marketplace"),
                    item.get("url"),
                )
        else:
            for field, level in [
                ("psa_9_price", "PSA 9"),
                ("psa_10_price", "PSA 10"),
                ("raw_price", "Ungraded"),
            ]:
                if value := amount(item.get(field)):
                    db["prices"].setdefault(key, {})[level] = dict(
                        usd=value, asOf=today, url=PI, basis="guide"
                    )
            pop = {
                k: int(item[k])
                for k in ["total_pop", *(f"psa_{n}" for n in range(1, 11))]
                if (item.get(k) or "").isdigit()
            }
            if "total_pop" in pop:
                pop["psa_total"] = pop.pop("total_pop")
                pop["psa_last_updated"] = item.get("psa_last_updated")
                db["pop"][key] = pop
    if not count:
        raise ValueError("Keine passenden Karten im Export")
    return count


def import_local(db, cards, lines):
    """Optional verified sales for any language, e.g. a German source."""
    for r in csv.DictReader(lines):
        if r["id"] not in cards or not r["url"].startswith("https://"):
            continue
        record(
            db["sales"],
            r["id"],
            tier(r["grader"], r["grade"]),
            r["date"],
            r.get("amount") or r.get("usd"),
            r["market"],
            r["url"],
            r["source"],
            r["currency"],
        )


def cardmarket(cards, payload, old):
    day = valid_day(payload["createdAt"][:10])
    if not day:
        raise ValueError("Ungültiger Preisstand")
    wanted = {c["cmId"] for c in cards.values() if c["cmId"]}
    guide = {}
    for item in payload["priceGuides"]:
        pid = item["idProduct"]
        if pid not in wanted:
            continue
        values = {k: amount(item.get(k)) for k in ("trend", "trend-holo", "avg30", "avg30-holo")}
        if not values["trend"]:
            continue
        guide[str(pid)] = {
            **old.get(str(pid), {}),
            **{k: v for k, v in values.items() if v},
            "updated": day,
        }
    if not guide:
        raise ValueError("Leerer Cardmarket-Preisstand")
    return {**old, **{k: v for k, v in guide.items() if day >= old.get(k, {}).get("updated", "")}}
