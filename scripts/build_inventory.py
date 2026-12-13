# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Generate the EN/DE coverage report from a single TCGdex snapshot."""

import csv
import datetime
import json
from collections import Counter, defaultdict

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from pullticker.paths import DATA, WEB

root = DATA / "inventory"
cache = root / "cache"
langs = ["de", "en"]


def load(lang, r):
    return json.loads((cache / f"{lang}_{r}.json").read_text())


day = datetime.date.fromtimestamp((cache / "en_cards.json").stat().st_mtime).isoformat()
sets = {lang: {x["id"]: x for x in load(lang, "sets")} for lang in langs}
series = {lang: {s["id"]: s["name"] for s in load(lang, "series")} for lang in langs}
sid = {}
for lang in langs:
    for s in series[lang]:
        for x in load(lang, "series_" + s)["sets"]:
            assert sid.setdefault(x["id"], s) == s
codes = list(dict.fromkeys([*sets["en"], *sets["de"]]))
regular = [k for k in codes if sid[k] != "tcgp"]
pocket = [k for k in codes if sid[k] == "tcgp"]
cards = defaultdict(list)
images = Counter()
records = []
for lang in langs:
    for c in load(lang, "cards"):
        k = c["id"].rsplit("-", 1)[0]
        assert k in codes
        if k in pocket:
            continue
        cards[k, lang].append(c)
        images[k, lang] += bool(c.get("image"))
        records.append(
            [
                lang.upper(),
                sid[k],
                k,
                c["id"],
                c["localId"],
                c["name"],
                c.get("image", ""),
                f"https://api.tcgdex.net/v2/{lang}/cards/" + c["id"],
            ]
        )


def count(k, lang):
    return len(cards[k, lang])


def total(k, lang):
    return sets[lang].get(k, {}).get("cardCount", {}).get("total")


def title(k, lang):
    return sets[lang].get(k, {}).get("name", "")


def status(k, lang):
    if k not in sets[lang]:
        return "Nur Karten-IDs" if count(k, lang) else "Kein Seteintrag"
    if not count(k, lang):
        return "Keine Einzelkarten"
    if not images[k, lang]:
        return "Keine Bildlinks"
    if count(k, lang) != total(k, lang) or images[k, lang] != count(k, lang):
        return "Lücken"
    return "Vollständig verlinkt"


def stats(k, lang):
    return [
        total(k, lang),
        count(k, lang),
        images[k, lang],
        count(k, lang) - images[k, lang],
        status(k, lang),
    ]


rows = [
    [
        k,
        series["en"][sid[k]],
        title(k, "de"),
        title(k, "en"),
        *stats(k, "de"),
        *stats(k, "en"),
        "EN aktiv" if k in ("sm3", "sv03.5") else "",
        f"https://api.tcgdex.net/v2/en/sets/{k}" if k in sets["en"] else "",
        f"https://api.tcgdex.net/v2/de/sets/{k}" if k in sets["de"] else "",
    ]
    for k in regular
]
manifest = root.parent / "library/cards.json"
if manifest.exists():
    loaded = Counter((k[:2], k[3:].rsplit("-", 1)[0]) for k in json.loads(manifest.read_text()))
    for r in rows:
        r[14] = " · ".join(
            lang.upper() + " " + str(loaded[lang, r[0]]) + "/" + str(count(r[0], lang))
            for lang in langs
            if loaded[lang, r[0]]
        )
    local = f"{sum(loaded.values()):,} Referenzen in {len(set(k for lang, k in loaded))} Sets indexiert. Die Spalte Player zeigt den Stand je Sprache. Verlinkte Bilder können beim Abruf fehlen.".replace(
        ",", "."
    )
else:
    local = "Englisch aktiv für 151 und Burning Shadows."


def summary(keys, lang):
    return [
        sum(k in sets[lang] for k in keys),
        sum(total(k, lang) or 0 for k in keys),
        sum(count(k, lang) for k in keys),
        sum(images[k, lang] for k in keys),
        sum(count(k, lang) - images[k, lang] for k in keys),
        sum(status(k, lang) == "Vollständig verlinkt" for k in keys),
    ]


sums = {lang: summary(regular, lang) for lang in langs}
byseries = []
for code in series["en"]:
    if code == "tcgp":
        continue
    group = [k for k in regular if sid[k] == code]
    byseries.append(
        [
            series["de"].get(code, ""),
            series["en"][code],
            *summary(group, "de"),
            *summary(group, "en"),
        ]
    )


def export(name, head, rows):
    with (root / name).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(head)
        writer.writerows(rows)


fields = (
    ["Set-ID", "Serie", "Set DE", "Set EN"]
    + [
        lang + " " + s
        for lang in ["DE", "EN"]
        for s in ["Soll", "Karten", "Bildlinks", "Ohne Bild", "Status"]
    ]
    + ["Player", "Quelle EN", "Quelle DE"]
)
card_fields = [
    "Sprache",
    "Serie",
    "Set-ID",
    "Karten-ID",
    "Nummer",
    "Name",
    "Bildbasis-URL",
    "Details",
]
export("Sets.csv", fields, rows)
export("Karten.csv", card_fields, records)
n = len(records)
pics = sum(images.values())
links = {
    lang: {c["id"] for k in regular for c in cards[k, lang] if c.get("image")} for lang in langs
}
other = sum(not r[6] and r[3] in links["de" if r[0] == "EN" else "en"] for r in records)
miss = sum(max(0, (total(k, lang) or 0) - count(k, lang)) for lang in langs for k in regular)
extra = sum(count(k, lang) for lang in langs for k in regular if k not in sets[lang])
assert n == sum(a[2] for a in sums.values()) and pics == sum(bool(r[6]) for r in records)
print(sums, n, pics, miss, extra, other, len(regular), len(pocket), len(links["de"] | links["en"]))
print(*byseries, sep="\n")


def fmt(n):
    return f"{n:,}".replace(",", ".")


wb = Workbook()
wb.remove(wb.active)


def style(cell, bg, fg, bold=False, size=11):
    cell.fill = PatternFill("solid", fgColor=bg)
    cell.font = Font(name="Calibri", size=size, bold=bold, color=fg)
    cell.alignment = Alignment(vertical="center", wrap_text=True)


def sheet(name, head, data, widths, freeze="B2", height=31):
    s = wb.create_sheet(name)
    s.sheet_view.showGridLines = False
    s.freeze_panes = freeze
    for i, w in enumerate(widths, 1):
        s.column_dimensions[get_column_letter(i)].width = w
    for i, row in enumerate([head] + data, 1):
        s.row_dimensions[i].height = 36 if i == 1 else height
        for j, val in enumerate(row, 1):
            cell = s.cell(i, j, val)
            style(
                cell,
                "163245" if i == 1 else "EDF5F6" if i % 2 == 0 else "FFFFFF",
                "FFFFFF" if i == 1 else "173344",
                i == 1 or j == 1,
            )
            if isinstance(val, int):
                cell.number_format = "#,##0"
            if isinstance(val, str) and val.startswith("https://"):
                cell.hyperlink = val
                cell.value = "Quelle öffnen"
                style(cell, "E3F5F0", "046956", True)
            if i > 1 and name == "Sets" and j in [9, 14]:
                style(
                    cell,
                    "D5F5E9"
                    if val == "Vollständig verlinkt"
                    else "FFF0CC"
                    if val != "Kein Seteintrag"
                    else "E4EBEF",
                    "153944",
                )
    s.auto_filter.ref = s.dimensions
    return s


summary_fields = ["Sets", "Soll", "Karten", "Bildlinks", "Ohne Bild", "Vollständig verlinkt"]
s = sheet(
    "Überblick",
    ["Pullticker · " + day, *summary_fields],
    [
        ["Deutsch", *sums["de"]],
        ["Englisch", *sums["en"]],
        ["Sprachsumme", *[sum(x) for x in zip(*sums.values())]],
    ],
    [26, 14, 16, 16, 16, 16, 21],
    height=30,
)
s.auto_filter.ref = None
notes = [
    (
        "Umfang",
        f"{len(regular)} unterschiedliche Set-IDs außerhalb von Pocket. Einschließlich Promos, Trainer-Kits und Sonderausgaben. Die Sprachsumme zählt überlappende Sets zweimal.",
    ),
    (
        "Karten",
        f"{fmt(n)} Einträge nach Sprache und Karten-ID. Druckvarianten wie Reverse Holo oder 1. Edition sind noch keine eigenen Zeilen.",
    ),
    (
        "Abdeckung",
        f"{fmt(pics)} Bildlinks ({pics / n:.1%}). Für {fmt(n - pics)} Einträge fehlt ein Bildlink. Die Dateien wurden nicht alle heruntergeladen oder auf Qualität geprüft.",
    ),
    (
        "Lücken",
        f"In den gelisteten Sets fehlen rechnerisch {fmt(miss)} Karten gegenüber der API-Sollzahl. {fmt(extra)} deutsche Einträge kommen ohne eigenen deutschen Seteintrag vor. Diese sind enthalten.",
    ),
    (
        "Ersatzbilder",
        f"Bei {fmt(other)} fehlenden Bildern gibt es die ID in der anderen Sprache mit Bildlink. Nur als Kandidat für den Bildabgleich verwenden. Sprache und Preis getrennt prüfen.",
    ),
    ("Lokaler Stand", local),
    (
        "Speicher",
        f"Mit {fmt(pics)} Bildlinks etwa {pics * 28367722 / 376 / 1e9:.2f} GB WebP. Für {fmt(n)} vollständige Kartenbilder etwa {n * 28367722 / 376 / 1e9:.2f} GB plus {n * 1057807 / 376 / 1e9:.2f} GB JSON. Dezimale GB, Stichprobe aus 376 Karten.",
    ),
    (
        "Suche",
        f"Alle SIFT-Deskriptoren als Float32 belegen geschätzt {n * 242564 / 376 * 128 * 4 / 1e9:.2f} GB vor Suchindex und Arbeitskopien. Empfehlung für den Ausbau: kompakte Vorauswahl, Detailsuche nur in passenden Sets.",
    ),
    (
        "Grenzen",
        "TCGdex ist ein Katalog mit Lücken. Ein fehlender deutscher Seteintrag beweist nicht, dass es die Ausgabe nie gab. Keine Aussage zu weltweiter Vollständigkeit.",
    ),
    (
        "Navigation",
        "Sets und Serien sind filterbar. Fehlende Bilder listet einzelne Karten. Karten.csv enthält zusätzlich alle erfassten Karten mit URL. Pocket ist separat aufgeführt.",
    ),
]
for i, (k, v) in enumerate(notes, 6):
    s.merge_cells(start_row=i, end_row=i, start_column=2, end_column=7)
    s.row_dimensions[i].height = 45
    style(s.cell(i, 1, k), "19445B", "FFFFFF", True)
    style(s.cell(i, 2, v), "EDF5F6" if i % 2 == 0 else "FFFFFF", "173344")
sheet(
    "Sets",
    fields,
    rows,
    [17, 23, 32, 34, 11, 11, 12, 12, 23, 11, 11, 12, 12, 23, 26, 17, 17],
    "E2",
    36,
)
sheet(
    "Serien",
    ["Serie DE", "Serie EN"] + [lang + " " + k for lang in ("DE", "EN") for k in summary_fields],
    byseries,
    [26, 28] + [11, 11, 11, 12, 13, 17] * 2,
    "C2",
)
sheet(
    "Fehlende Bilder",
    card_fields[:6] + ["Details"],
    [r[:6] + [r[7]] for r in records if not r[6]],
    [13, 13, 18, 24, 14, 46, 19],
    "C2",
    23,
)
sheet(
    "Pocket separat",
    ["Set-ID", "Name DE", "Name EN", "Soll DE", "Soll EN"],
    [[k, title(k, "de"), title(k, "en"), total(k, "de"), total(k, "en")] for k in pocket],
    [15, 34, 34, 13, 13],
)
needs = [
    [
        "1 · Identität",
        "Set und Sprache",
        "Set-ID, Serie, Set-Code, Drucksprache, Lokalnummer, offizieller Nenner, Name, Seltenheit, Illustrator. Alternative Nummerierungen abgleichen.",
    ],
    [
        "1 · Referenz",
        "Kartenbild",
        "Vorderseite je Druck, Auflösung, Quelle, Lizenzstatus, Hash und Qualitätsprüfung. Fehlende Scans ergänzen. Gleiche Artworks und Reprints gruppieren.",
    ],
    [
        "1 · Varianten",
        "Konkreter Druck",
        "Normal, Holo, Reverse, Stempel, 1st Edition, Unlimited, Sonderdruck. Eigene Varianten-ID und externe Produkt-IDs je Markt.",
    ],
    [
        "2 · Erkennung",
        "Gemischte Openings",
        "Vorauswahl über Motiv, Setzeichen, Sprache und Nummer. Geometrisch bestätigen. Unbekannte Sets und unsichere Folien offen lassen.",
    ],
    [
        "2 · Video",
        "Testmaterial",
        "Beschriftete Clips mit Neigung, Reflexen, Fingern, schwachem Licht, Kartenwechseln, echten Duplikaten und Rückblicken. Getrennte Aufnahmen für Tests.",
    ],
    [
        "2 · Qualität",
        "Centering und Ecken",
        "Layouts je Ära, echte Referenzmessungen und gute Nahaufnahmen. Nur aus sichtbaren Originalen messen. Für Gesamtnote zusätzlich Rückseite und Oberfläche prüfen.",
    ],
    [
        "2 · Produkte",
        "Kosten",
        "Produkt je Region und Sprache, Booster pro Einheit, enthaltene Sets und Sonderkarten, Kaufpreis, Menge, Währung und Zeitpunkt. Mischprodukte gesondert führen.",
    ],
    [
        "3 · Rohpreise",
        "Alle Drucke",
        "Ungraded mit Zustand, Währung, Preisart, Anbieter, Zeitpunkt, Varianten- und Sprachbezug. Cardmarket-Trend separat halten.",
    ],
    [
        "3 · Last sold",
        "Hits",
        "Verkäufe für Ungraded, PSA 9, PSA 10 und optional PSA 8. Transaktions-ID, Preis, Währung, Datum, Sprache, Zustand, Quelle und Link speichern. Bundles und verdächtige Verkäufe ausschließen.",
    ],
    [
        "3 · Top 10",
        "Set-Rangliste",
        "PSA-10-Preisabdeckung auch außerhalb bisheriger Hits prüfen. Fehlende Daten und Stand ausweisen. Keine Promo- oder Sonderdrucke in Boosterlisten mischen.",
    ],
    [
        "3 · Betrieb",
        "Aktualisierung",
        "Abruflimits und Nutzungsrechte prüfen, Fehlerliste und Datenalter überwachen, Duplikate bereinigen, Sicherungen und Versionsstände einplanen.",
    ],
]
sheet(
    "Datenbedarf",
    ["Phase", "Bereich", "Benötigte Informationen und Prüfungen"],
    needs,
    [23, 29, 91],
    height=51,
)
sources = [
    [lang.upper(), r, "https://api.tcgdex.net/v2/" + lang + "/" + r]
    for lang in langs
    for r in ["sets", "cards", "series"] + ["series/" + k for k in series[lang]]
]
sheet("Quellen", ["Sprache", "API-Endpunkt", "Abruf " + day], sources, [17, 32, 27], height=21)
wb.save(root / "Pullticker-Setkatalog.xlsx")
check = load_workbook(root / "Pullticker-Setkatalog.xlsx", read_only=True)
assert (
    check["Sets"].max_row == len(regular) + 1 and check["Fehlende Bilder"].max_row == n - pics + 1
)
check.close()
page = (
    (WEB / "inventory.html")
    .read_text()
    .replace("__TOTAL__", str(len(rows)))
    .replace("__CARDS__", fmt(n))
    .replace("__DAY__", day)
)
(root / "index.html").write_text(page.replace("__ROWS__", json.dumps(rows).replace("<", r"\u003c")))
