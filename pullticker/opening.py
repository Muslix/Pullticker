# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Frame-independent opening state. The same code serves local tests and external sources."""

import math
import uuid
from collections import deque
from decimal import ROUND_HALF_UP, Decimal


def cents(n):
    return int((Decimal(str(n)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def classify(events):
    pack = 0
    seen = set()
    ordinary = set()
    previous = None
    special = False

    def regular(row):
        return not row["hit"]

    for i, row in enumerate(events):
        nxt = events[i + 1] if i + 1 < len(events) else None
        gap = row["t"] - previous["end"] if previous else math.inf
        sequence = nxt and regular(nxt) and nxt["id"] != row["id"] and nxt["t"] - row["end"] < 4
        if regular(row) and (not pack or (sequence and (gap >= 4 or special or len(seen) >= 10))):
            pack += 1
            seen.clear()
            ordinary.clear()
            special = False
        review = not regular(row) and (len(ordinary) < 2 or gap >= 4 or special)
        if regular(row):
            ordinary.add(row["id"])
        else:
            special = True
        row.update(
            pack=pack,
            reason="Bereits gezählt"
            if row["id"] in seen
            else "Vergleich / Rückblick"
            if review
            else "Gezählt",
        )
        if row["reason"] == "Gezählt":
            seen.add(row["id"])
        previous = row


def proof(frames, number):
    values = [(f.get("quality") or {}).get("print", {}) for f in frames]
    good = [
        p
        for p in values
        if p.get("symbol", 0) >= 0.64
        and p.get("strength", 0) >= 0.69
        and p.get("margin", 0) >= 0.01
        and p.get("read") is not None
    ]
    matches = sum(str(p["read"]).lstrip("0") == str(number).lstrip("0") for p in good)
    strong = [p for p in good if p["margin"] >= 0.03 and p["strength"] >= 0.78]

    def agrees(k):
        return sum(p.get(k, 0) >= 0.64 for p in values) >= 2

    return dict(
        name=agrees("title"),
        mark=agrees("symbol"),
        supported=any("symbol" in p for p in values),
        number=matches >= 3 and matches >= len(good) * 0.7,
        matches=matches,
        reads=len(good),
        conflict=not matches and len(strong) >= 3 and len({p["read"] for p in strong}) == 1,
    )


def decide_finish(card, row, frames):
    if row.get("manual") or row.get("override") or "Reverse Holo" not in card["variants"]:
        return
    if card["setKey"] == "sm3-en":
        bands = [f["t"] for f in frames if (f.get("reflection") or {}).get("spectral", 0) >= 35]
        if len(bands) >= 2 and bands[-1] - bands[0] > 0.14:
            row.update(variant="Reverse Holo", spectral=True)
        return
    if card["setKey"] != "sv03.5-en":
        return
    regions = [
        f["reflection"]["region"] for f in frames if (f.get("reflection") or {}).get("region")
    ]
    row["reflex"] = regions[-1] if regions else None
    votes = sorted(
        (f["stamp"] for f in frames if abs(f.get("stamp") or 0) >= 0.62), key=abs, reverse=True
    )[:6]
    if not votes:
        return
    top = votes[0]
    agrees = (
        row["reflex"] == "Textfeld"
        if top > 0
        else row["reflex"] == "Motiv" and "Holo" in card["variants"]
    )
    same = sum(v * top > 0 and abs(v) >= (0.62 if agrees else 0.68) for v in votes)
    if (same < 2 and abs(top) < 0.90) or same <= len(votes) / 2:
        return
    variant = "Reverse Holo" if top > 0 else next(iter(card["variants"]))
    if row.get("optical") and row["variant"] == variant and (not agrees or row.get("supported")):
        return
    row.update(optical=True, supported=agrees, variant=variant)


def seconds(value):
    t = float(value)
    if not math.isfinite(t) or t < 0:
        raise ValueError("Ungültige Videozeit")
    return t


def config(data):
    cost = float(data["cost"])
    qty, packs = int(data["qty"]), int(data["packs"])
    if not (0 <= cost <= 999999 and 1 <= qty <= 9999 and 1 <= packs <= 999):
        raise ValueError("Ungültiger Einkauf")
    return dict(
        cost=str(cost),
        qty=str(qty),
        packs=str(packs),
        set=str(data["set"]),
        product=str(data["product"]),
    )


class Opening:
    def __init__(self, cards):
        self.cards = cards
        self.events = []
        self.manual = []
        self.unknown = []
        self.config = None
        self.reset()

    def reset(self):
        self.recent = deque(maxlen=2)
        self.pending = deque(maxlen=6)
        self.pool = deque(maxlen=60)
        self.current = None
        self.active = None
        self.shown = self.seen = self.last = -2
        self.notice = ""

    def preferred_set(self, t):
        """Break reprint ties only within a continuous run of the same pack."""
        if self.config:
            return self.config["set"]
        if len(self.recent) < 2:
            return None
        a, b = self.recent
        if not (0 <= t - self.seen <= 1.2 and 0 <= t - a["t"] < 4):
            return None
        if a["id"] == b["id"] or a["pack"] != b["pack"]:
            return None
        if any(e["hit"] or e.get("removed") or e["reason"] != "Gezählt" for e in (a, b)):
            return None
        first, second = (self.cards[e["id"]]["setKey"] for e in (a, b))
        return first if first == second else None

    def new(self, key, t, variant=None):
        card = self.cards[key]
        options = card["variants"]
        return dict(
            id=key,
            hit=bool(card["hit"]),
            t=t,
            end=t,
            key=str(uuid.uuid4()),
            variant=variant if variant in options else next(iter(options)),
        )

    def restore(self, data):
        """Preserve unavailable rows separately so a reduced index never destroys them."""
        cfg = config(data["config"]) if data.get("config") else None
        events, manual, unknown = [], [], []
        used = set()
        previously_counted = set()
        for source in ("events", "manual", "unknown"):
            for old in data.get(source, []):
                if not isinstance(old, dict):
                    continue
                try:
                    key = old["id"]
                    if key not in self.cards:
                        unknown.append(old)
                        continue
                    row = self.new(key, seconds(old["t"]), old.get("variant"))
                    if isinstance(old.get("hit"), bool):
                        row["hit"] = old["hit"]
                    elif old.get("reason") == "Vergleich / Rückblick":
                        row["hit"] = True
                    row["end"] = max(row["t"], seconds(old.get("end", row["t"])))
                    if old.get("key") and old["key"] not in used:
                        row["key"] = str(uuid.UUID(old["key"]))
                    used.add(row["key"])
                    if "hit" not in old and old.get("reason") == "Gezählt":
                        previously_counted.add(row["key"])
                    for field in ("removed", "override", "optical", "spectral", "supported"):
                        if field in old:
                            row[field] = bool(old[field])
                    if "reflex" in old and old["reflex"] in ("Textfeld", "Motiv", None):
                        row["reflex"] = old["reflex"]
                    if source == "manual" or old.get("manual"):
                        row.update(manual=True, pack=max(1, int(old.get("pack") or 1)))
                        manual.append(row)
                    else:
                        events.append(row)
                except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
                    unknown.append(old)
        self.events = sorted(events, key=lambda e: e["t"])
        # Older ledgers stored the decision but not the price-based hit flag.
        # Preserve evidence that a row already counted before the price changed.
        if previously_counted:
            classify(self.events)
            for row in self.events:
                if row["key"] in previously_counted and row["reason"] == "Vergleich / Rückblick":
                    row["hit"] = False
        self.manual, self.unknown, self.config = manual, unknown, cfg
        self.reset()

    def action(self, data):
        op = data["op"]
        if op == "init":
            self.restore(data.get("db") or {})
        elif op == "seek":
            self.reset()
        elif op == "clear":
            self.events.clear()
            self.manual.clear()
            self.unknown.clear()
            self.reset()
        elif op == "config":
            self.config = config(data["config"])
        elif op == "add":
            row = self.new(data["id"], seconds(data["t"]), data.get("variant"))
            pack = next((e.get("pack") for e in reversed(self.events) if e["t"] <= row["t"]), 1)
            row.update(manual=True, pack=pack or 1)
            self.manual.append(row)
        elif op in ("variant", "remove"):
            row = next((r for r in self.events + self.manual if r["key"] == data["key"]), None)
            if not row:
                raise ValueError("Unbekannter Pull")
            if op == "variant":
                if data["variant"] not in self.cards[row["id"]]["variants"]:
                    raise ValueError("Unbekannte Variante")
                row.update(variant=data["variant"], override=True)
            elif row.get("manual"):
                self.manual.remove(row)
            else:
                row["removed"] = True
        else:
            raise ValueError("Unbekannte Aktion")
        return self.snapshot()

    def snapshot(self):
        classify(self.events)
        counted = [
            e for e in self.events if not e.get("removed") and e["reason"] == "Gezählt"
        ] + self.manual
        counted.sort(key=lambda e: -e["t"])
        prices = [self.cards[e["id"]]["variants"].get(e["variant"]) for e in counted]
        worth = sum(cents(p) for p in prices if p is not None)
        cfg = self.config
        spent = cents(cfg["cost"]) * int(cfg["qty"]) if cfg else None
        display = None
        if self.active and self.current:
            c = self.cards[self.active]
            variant = self.current["variant"]
            value = c["variants"][variant]
            display = dict(
                id=c["id"],
                setName=c["setName"],
                lang=c["lang"],
                name=c["name"],
                original=c["original"],
                number=c["number"],
                variant=variant,
                hit=self.current["hit"],
                cents=None if value is None else cents(value),
            )
        return dict(
            display=display,
            events=self.events,
            manual=self.manual,
            unknown=self.unknown,
            config=cfg,
            current=self.current and self.current["key"],
            active=self.active,
            notice=self.notice,
            rows=[r["key"] for r in counted],
            balance=dict(
                count=len(prices),
                missing=prices.count(None),
                packs=max((r["pack"] for r in counted), default=0),
                planned=int(cfg["packs"]) * int(cfg["qty"]) if cfg else None,
                worth=worth,
                spent=spent,
                difference=worth - spent if cfg else None,
            ),
        )

    def begin(self, card, t):
        self.pool.clear()
        key = card["id"]
        self.current = next(
            (
                e
                for e in self.events
                if e["id"] == key
                and e["t"] - 0.5 <= t <= e["end"] + 0.5
                and not any(o["id"] != key and e["end"] < o["t"] <= t for o in self.events)
            ),
            None,
        )
        replay = self.current is not None
        if not replay:
            self.current = self.new(key, t)
            self.events.append(self.current)
            self.events.sort(key=lambda e: e["t"])
        self.recent.append(self.current)
        self.shown = t
        self.active = key
        classify(self.events)
        row = self.current
        self.notice = (
            "Entfernt"
            if row.get("removed")
            else "Bereits gezählt"
            if replay and row["reason"] == "Gezählt"
            else row["reason"]
        )

    def confirm(self, sample):
        t, key = sample["t"], sample["id"]
        if key and self.active and key != self.active:
            a, b = self.cards[self.active], self.cards[key]
            if a["code"] == b["code"] and a["number"].lstrip("0") == b["number"].lstrip("0"):
                key = sample["id"] = None
        self.pending.append(sample)
        if not key:
            return []
        if key == self.active:
            return [sample]
        same = [p for p in self.pending if p["id"] == key and t - p["t"] <= 0.55]
        direct = [p for p in same if not (p.get("quality") or {}).get("flow")]
        if len(direct) < 2 or t - self.shown < 0.33:
            return []
        card = self.cards[key]
        check = proof(same, card["number"])
        if check["conflict"] or (card.get("energyProof") and not check["number"]):
            return []
        if len(same) < 3 and (
            max(p["points"] for p in direct) < 24 or self.pending[-2]["id"] != key
        ):
            return []
        return same

    def feed(self, t, raw):
        t = seconds(t)
        if t < self.last:
            self.reset()
        if t - self.seen > 1.2:
            self.active = None
        accepted = []
        if t != self.last:
            self.last = t
            card = raw.get("card")
            sample = {k: raw.get(k) for k in ("points", "quality", "stamp", "reflection")}
            sample.update(t=t, id=card["id"] if card else None)
            accepted = self.confirm(sample)
            if accepted:
                if self.active != card["id"]:
                    self.begin(card, t)
                    self.pending.clear()
                self.seen = t
                self.current["end"] = max(t, self.current["end"])
                self.pool.extend(accepted)
                decide_finish(card, self.current, self.pool)
        active = self.cards.get(self.active)
        return dict(
            card=active,
            samples=accepted,
            proof=proof(self.pool, active["number"]) if active else None,
            state=self.snapshot(),
        )
