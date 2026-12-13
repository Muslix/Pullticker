# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Weekly market cache. All network and file writes happen outside detection."""

import csv
import io
import json
import logging
import os
import threading
import time
from collections import Counter
from itertools import zip_longest

import requests

from pullticker.cards.catalog import priced
from pullticker.paths import DATA
from pullticker.pricing import pkmnprices
from pullticker.pricing.market_cache import exclusive, merged_sales, publish, read_cache
from pullticker.pricing.market_import import (
    PI,
    cardmarket,
    import_bulk,
    import_local,
    record,
    tier,
)
from pullticker.pricing.price_feed import DAY, Feed, retry_seconds
from pullticker.pricing.ranks import live_rankings

WEEK = 7 * 86400
CM = "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json"
log = logging.getLogger("prices")


def local_data(name):
    path = (DATA / ".local") / (name + ".json")
    return json.loads(path.read_bytes()) if path.exists() else {}


def due(db, key, now):
    return (
        now - db["checked"].get(key, -WEEK) >= WEEK and now - db["failed"].get(key, -3600) >= 3600
    )


def single_queue(products, db, now, priority, seed):
    """Keep adding cards even when recurring checks alone exceed the quota."""
    urgent, new, recurring = [], [], []
    for c in products:
        key = c["id"]
        check = "pi:" + key
        if not due(db, check, now):
            continue
        if key in priority:
            urgent.append(c)
        elif check in db["checked"]:
            recurring.append(c)
        else:
            new.append(c)

    yield from sorted(urgent, key=lambda c: (not c["hit"], priority[c["id"]]))
    new.sort(
        key=lambda c: (
            c["setKey"] not in ("sv03.5-en", "sm3-en"),
            not c["hit"],
            c["id"] in seed,
            -(c["price"] or 0),
            c["id"],
        )
    )
    recurring.sort(key=lambda c: db["checked"]["pi:" + c["id"]])
    if recurring and now - db["checked"]["pi:" + recurring[0]["id"]] >= 3 * WEEK:
        groups = recurring, new
    else:
        groups = new, recurring
    for pair in zip_longest(*groups):
        yield from (card for card in pair if card is not None)


class Market:
    def __init__(self, cards, cache=DATA / ".cache/market.json"):
        self.path = cache
        self.pk_languages = (
            os.getenv("PULLTICKER_PKMN_LANGUAGES", "").upper().split(",")
            if os.getenv("PKMNPRICES_API_KEY")
            else []
        )
        self.cards = cards
        self.original = cards.copy()
        self.pending = {}
        self.resume_at = 0
        self.eligible = {}
        counts = Counter(c["tcgId"] for c in cards.values() if c["tcgId"])
        self.products = {c["tcgId"]: c for c in cards.values() if counts[c["tcgId"]] == 1}
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.revision = 0
        self.status = {"running": False, "errors": []}
        self.seed = local_data("sales")
        self.base_ranks = local_data("ranks")
        self.feed = Feed()
        db = read_cache(cache)
        self.pending.update(db.get("pending", {}))
        self.resume_at = db["failed"].get("limit", 0) + 3600
        self.refresh(db)

    def refresh(self, db):
        sales = merged_sales(self.seed, db["sales"])
        cards = self.cards.copy()
        if db["checked"].get("cm") != self.status.get("cmChecked") or self.revision == 0:
            self.apply_guide(db, cards)
            self.status["cardmarketCards"] = sum(
                str(c["cmId"]) in db["guide"] for c in cards.values()
            )
        ranks = live_rankings(cards, db["prices"], self.base_ranks, PI)
        self.cards.update(cards)
        self.sales = sales
        self.prices = {k: v.copy() for k, v in db["prices"].items()}
        self.pop = db["pop"].copy()
        self.ranks = ranks
        self.revision += 1
        self.eligible = {
            k.split(":", 1)[1]: v + WEEK
            for k, v in db["checked"].items()
            if k.startswith(("pkmn:", "pi:"))
        }
        self.status.update(
            revision=self.revision,
            archive=len(sales),
            populations=len(self.pop),
            psa10=sum("PSA 10" in rows for rows in sales.values()),
            psa9=sum("PSA 9" in rows for rows in sales.values()),
            cardmarket=len(db["guide"]),
            cmChecked=db["checked"].get("cm"),
            checked=sum(k.startswith("pi:") for k in db["checked"]),
            products=len(self.products),
            bulk=bool(os.getenv("POKEINVEST_BULK_KEY")),
            total=len(cards),
        )

    def apply_guide(self, db, cards):
        for key, card in self.original.items():
            entry = db["guide"].get(str(card["cmId"]))
            if entry and entry["updated"] >= card["date"]:
                cards[key] = priced(card, entry)

    def prioritize(self, key):
        if self.eligible.get(key, 0) > time.time():
            return
        if (
            self.cards[key]["tcgId"] not in self.products
            and self.cards[key]["lang"] not in self.pk_languages
        ):
            return
        if key in self.pending or (os.getenv("POKEINVEST_BULK_KEY") and not self.pk_languages):
            return
        with self.lock:
            self.pending[key] = time.time()
        self.wake.set()

    def update(self, session):
        with exclusive(self.path) as acquired:
            if not acquired:
                return
            db = read_cache(self.path)
            self.resume_at = 0
            self.status.update(running=True, errors=[], retryAt=db["failed"].get("limit", 0) + 3600)
            self.seed = local_data("sales")
            try:
                self.download(db, session)
            finally:
                with self.lock:
                    db["pending"] = self.pending.copy()
                publish(self.path, db)
                self.refresh(db)
                self.status.update(running=False)

    def download(self, db, session):
        now = time.time()

        def run(key, fn):
            if not due(db, key, now):
                return True
            try:
                fn()
            except (
                requests.RequestException,
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                csv.Error,
            ) as err:
                db["failed"][key] = now
                code = getattr(getattr(err, "response", None), "status_code", None)
                msg = f"{key} · {code or type(err).__name__}"
                self.status["errors"] = (self.status["errors"] + [msg])[-5:]
                log.warning("Preise %s", msg)
                if code in (401, 403, 429) and key.startswith("pi:"):
                    retry = err.response.headers.get("Retry-After", "")
                    db["failed"]["limit"] = (
                        time.time() + max(3600, retry_seconds(retry, time.time())) - 3600
                    )
                return False
            db["checked"][key] = time.time()
            db["failed"].pop(key, None)
            return True

        def guide():
            with session.get(CM, timeout=(6, 50)) as r:
                r.raise_for_status()
                db["guide"] = cardmarket(self.cards, r.json(), db["guide"])

        run("cm", guide)
        if db["checked"].get("cm") != self.status.get("cmChecked"):
            publish(self.path, db)
            self.refresh(db)
        local = DATA / "market-sales.csv"
        if local.exists():
            with local.open(encoding="utf-8-sig", newline="") as f:
                run("local", lambda: import_local(db, self.cards, f))

        pkmn_key = os.getenv("PKMNPRICES_API_KEY")
        if pkmn_key:
            with self.lock:
                urgent = self.pending.copy()
            for lang in os.getenv("PULLTICKER_PKMN_LANGUAGES", "").upper().split(","):
                if lang in pkmnprices.LANG:
                    pkmnprices.update(
                        session,
                        pkmn_key,
                        lang,
                        db,
                        self.cards,
                        run,
                        record,
                        tier,
                        lambda: publish(self.path, db),
                        urgent,
                    )
        bulk = os.getenv("POKEINVEST_BULK_KEY")
        if bulk:
            products = self.products
            for kind in ("pop", "sales"):

                def download_file():
                    params = {"language": "english", "sealed": "exclude"} if kind == "sales" else {}
                    with session.get(
                        f"{PI}/api/v1/{kind}-export.csv",
                        params=params,
                        stream=True,
                        headers={"X-API-Key": bulk},
                        timeout=(10, 90),
                        allow_redirects=False,
                    ) as r:
                        r.raise_for_status()
                        r.raw.decode_content = True
                        import_bulk(
                            db,
                            products,
                            io.TextIOWrapper(r.raw, encoding="utf-8-sig", newline=""),
                            kind,
                        )

                run("bulk:" + kind, download_file)
            return

        # Never drain the allowance at startup. One request per worker pass.
        feed = self.feed
        now = time.time()
        db["requests"] = sorted(stamp for stamp in db["requests"] if now - stamp < DAY)
        with self.lock:
            self.pending = {
                k: v
                for k, v in self.pending.items()
                if k in self.cards
                and now - max(db["checked"].get("pi:" + k, 0), db["checked"].get("pkmn:" + k, 0))
                >= WEEK
            }
            priority = self.pending.copy()
        jobs = single_queue(self.products.values(), db, now, priority, self.seed)
        card = next(jobs, None)

        def is_hit(c):
            return bool(c and c["hit"] and c["id"] in priority)

        if card and now >= feed.when(db, now, is_hit(card)):
            key = card["id"]
            db["requests"].append(now)
            if not is_hit(card):
                db["lastBackground"] = now
            # A crash during a request must not replenish the local quota.
            db["pending"] = priority.copy()
            publish(self.path, db)
            if run("pi:" + key, lambda: feed.fetch(session, card, db)):
                with self.lock:
                    self.pending.pop(key, None)
                priority.pop(key, None)
            card = next(jobs, None)
        self.resume_at = feed.when(db, now, is_hit(card)) if card else 0
        self.status.update(
            calls24h=len(db["requests"]),
            limit=feed.limit,
            transport=feed.mode,
            reserved=feed.reserve,
            queuedHits=sum(bool(self.cards[k]["hit"]) for k in priority),
            nextRequest=self.resume_at,
            retryAt=db["failed"].get("limit", 0) + 3600 if db["failed"].get("limit") else 0,
        )

    def start(self):
        def loop():
            with requests.Session() as session:
                session.headers["User-Agent"] = "Pullticker/1.0 local card catalogue"
                while True:
                    try:
                        self.update(session)
                    except Exception:
                        self.status.update(
                            running=False, errors=["Abruf fehlgeschlagen · siehe Serverlog"]
                        )
                        log.exception("Preisaktualisierung")
                    wait = self.resume_at - time.time()
                    self.wake.wait(min(3600, max(0.1, wait)) if self.resume_at else 3600)
                    self.wake.clear()

        threading.Thread(target=loop, daemon=True, name="market").start()


if __name__ == "__main__":
    from pullticker.cards.catalog import index_rows, load

    market = Market(load(index_rows())[0])
    market.update(requests.Session())
    print(market.status)
