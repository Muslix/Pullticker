# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Generate exports from the same live snapshot as the recognition engine."""

import csv
import io


def prices_csv(cards, sales, pop, only_hits=False):
    f = io.StringIO(newline="")
    writer = csv.writer(f, delimiter=";")
    grades = ["Ungraded", "PSA 9", "PSA 10"]
    writer.writerow(
        [
            "Player-ID",
            "Set",
            "Sprache",
            "Nummer",
            "Name",
            "Anzeigename",
            "Variante",
            "CM Trend EUR",
            "Stand",
            "PSA Gesamt",
            "PSA 10 Anzahl",
            "PSA Stand",
        ]
        + [
            g + " " + field
            for g in grades
            for field in ["Preis", "Währung", "Datum", "Anbieter", "Quelle"]
        ]
    )

    def number(x):
        return str(x).replace(".", ",") if x is not None else ""

    for key, c in cards.items():
        if only_hits and not c["hit"]:
            continue
        for variant, price in c["variants"].items():
            lookup = (
                key + "#reverse"
                if variant == "Reverse Holo"
                else key
                if variant == next(iter(c["variants"]))
                else None
            )
            counts = pop.get(lookup, {})
            cells = [
                key,
                c["setName"],
                c["lang"],
                c["number"],
                c["original"],
                c["name"],
                variant,
                number(price),
                c["date"],
                counts.get("psa_total"),
                counts.get("psa_10"),
                counts.get("psa_last_updated"),
            ]
            for grade in grades:
                sale = sales.get(lookup, {}).get(grade, {})
                cells.extend(
                    [
                        number(sale.get("usd") or sale.get("eur")),
                        sale.get("currency", "USD" if sale else ""),
                        sale.get("date"),
                        sale.get("source"),
                        sale.get("url"),
                    ]
                )
            writer.writerow(
                [
                    "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
                    for v in cells
                ]
            )
    return f.getvalue().encode("utf-8-sig")
