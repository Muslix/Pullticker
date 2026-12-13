# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

from pullticker.pricing import market as m
from pullticker.pricing import market_import as ingest
from pullticker.pricing import pkmnprices as pk
from pullticker.pricing.market_cache import exclusive, merged_sales
from pullticker.pricing.ranks import live_rankings
from tests.fixtures import catalog_fixture


class Prices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cards, _ = catalog_fixture()
        cls.card = cards["006"]

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "market.json"
        self.db = m.read_cache(self.path)
        self.item = dict(
            name="Charizard ex #6",
            currency="USD",
            tcgplayer_id=self.card["tcgId"],
            population=dict(psa_total=700, psa_10=90),
            ungraded=None,
            graded=[
                dict(
                    grader="PSA",
                    grade="10",
                    median_usd=66,
                    newest_sale=dict(usd=50, date="2025-01-02"),
                )
            ],
        )

    def test_keep_newest_per_grade(self):
        ingest.import_one(self.db, self.card, self.item)
        ingest.import_one(self.db, self.card, dict(self.item, graded=[]))
        for day, price in [
            ("2025-01-01", 999),
            ("2025-01-02", 999),
            ("2025-01-03", 0),
            ("2099-01-01", 1),
            ("invalid", 1),
        ]:
            m.record(self.db["sales"], "006", "PSA 10", day, price, "eBay", "https://example.org")
        self.assertEqual(self.db["sales"]["006"]["PSA 10"]["usd"], 50)
        self.assertEqual(self.db["prices"]["006"]["PSA 10"]["usd"], 66)
        self.assertEqual(self.db["pop"]["006"]["psa_total"], 700)
        m.record(self.db["sales"], "006", "PSA 10", "2025-01-03", 51, "eBay", "https://example.org")
        self.assertEqual(self.db["sales"]["006"]["PSA 10"]["usd"], 51)

    def test_unrelated_prints(self):
        for wrong in [
            dict(tcgplayer_id="1"),
            dict(name="Charizard ex #16"),
            dict(name="Charizard ex [Reverse Holo] #6"),
            dict(currency="EUR"),
        ]:
            with self.assertRaises(ValueError):
                ingest.import_one(self.db, self.card, dict(self.item, **wrong))
        self.assertFalse(ingest.matching(dict(self.card, lang="DE"), self.item))
        self.assertEqual(self.db["sales"], {})

    @patch.dict("os.environ", {"PULLTICKER_PRICE_TRANSPORT": "rest"}, clear=True)
    @patch("pullticker.pricing.market.time.sleep")
    def test_restart_expiry_empty_rate_limit(self, sleep):
        now = 1750000000
        self.db["checked"]["cm"] = now + 30 * m.WEEK
        m.publish(self.path, self.db)

        def run():
            obj = m.Market({"006": self.card}, self.path)
            obj.update(session)
            return obj

        session = MagicMock()
        result = session.get.return_value.__enter__.return_value
        result.json.return_value = self.item
        with patch("pullticker.pricing.market.time.time", return_value=now):
            run()
            again = run()
            self.assertEqual(again.sales["006"]["PSA 10"]["usd"], 50)
            self.assertEqual(session.get.call_count, 1)
        result.json.return_value = dict(self.item, graded=[])
        with patch("pullticker.pricing.market.time.time", return_value=now + m.WEEK + 1):
            self.assertEqual(run().sales["006"]["PSA 10"]["usd"], 50)
            run()
            self.assertEqual(session.get.call_count, 2)
        result.status_code = 429
        result.headers = {"Retry-After": "6000"}
        result.raise_for_status.side_effect = requests.HTTPError("429", response=result)
        with patch("pullticker.pricing.market.time.time", return_value=now + 3 * m.WEEK):
            with self.assertLogs("prices"):
                self.assertEqual(run().sales["006"]["PSA 10"]["usd"], 50)
            run()
            self.assertEqual(session.get.call_count, 3)
            self.assertEqual(m.read_cache(self.path)["checked"]["pi:006"], now + m.WEEK + 1)

    def test_bulk_and_german_file(self):
        products = {self.card["tcgId"]: self.card}
        pop = "tcgplayer_id,name,number,language,psa_9_price,psa_10_price,total_pop,psa_10\n502558,Charizard ex,6,English,25,60,99,10\n"
        sales = "tcgplayer_id,name,number,grader,grade,currency,price_usd,sale_date\n502558,Charizard ex #6,6,PSA,10,USD,49,2025-02-01\n"
        m.import_bulk(self.db, products, io.StringIO(pop), "pop")
        m.import_bulk(self.db, products, io.StringIO(sales), "sales")
        self.assertEqual(self.db["sales"]["006"]["PSA 10"]["usd"], 49)
        self.assertEqual(self.db["pop"]["006"]["psa_10"], 10)
        self.assertEqual(self.db["prices"]["006"]["PSA 10"]["usd"], 60)
        local = "id,currency,amount,grader,grade,date,market,source,url\nde-1,EUR,14.95,PSA,9,2025-04-04,eBay,Test,https://example.org\n"
        m.import_local(self.db, {"de-1": {}}, io.StringIO(local))
        self.assertEqual(self.db["sales"]["de-1"]["PSA 9"]["eur"], 14.95)

    def test_pkmn_exact(self):
        c = dict(
            self.card,
            lang="DE",
            id="de-test",
            original="Glurak-ex",
            variants={"Holo": 3, "Reverse Holo": 4},
        )
        other = dict(
            id=57, name="Glurak ex", number="6", total_set_number="165", set={"name": "151"}
        )
        self.assertEqual(pk.mapping({"de-test": c}, "DE", [other]), {"de-test": 57})
        self.assertFalse(pk.mapping({"de-test": c}, "EN", [other]))
        self.assertFalse(pk.mapping({"de-test": c}, "DE", [other, dict(other, id=2)]))
        sale = dict(
            variant="Holofoil",
            sold_at="2025-01-22",
            grade="10",
            grader="PSA",
            attribution="exact",
            price=33,
            currency="EUR",
            listing_url="https://example.org",
        )
        pop = dict(variant="Holofoil", graders={"PSA": dict(total=40, grades={"10": 30})})
        pk.ingest(
            self.db,
            c,
            [pop],
            [
                sale,
                dict(sale, variant="Reverse Holofoil", price=21),
                dict(sale, attribution="shared", price=18, sold_at="2025-02-21"),
            ],
            m.record,
            m.tier,
        )
        self.assertEqual(self.db["pop"]["de-test"]["psa_10"], 30)
        self.assertEqual(self.db["sales"]["de-test"]["PSA 10"]["eur"], 33)
        self.assertEqual(self.db["sales"]["de-test#reverse"]["PSA 10"]["eur"], 21)

    def test_quota_shared_with_new_cards(self):
        now = 40 * m.WEEK
        self.db["checked"] = {
            "pi:recent": now - 1,
            "pi:due": now - m.WEEK,
            "pi:old": now - 3 * m.WEEK,
        }
        cards = [dict(self.card, id=k) for k in ["recent", "due", "old", "new", "seen"]]
        queue = m.single_queue(cards, self.db, now, {"seen": now, "recent": now}, {})
        self.assertEqual([c["id"] for c in queue], ["seen", "old", "new", "due"])

    def test_cm_preserve(self):
        pid = self.card["cmId"]
        old = {str(pid): dict(trend=9, updated="2025-03-03")}
        guide = dict(createdAt="2025-01-01", priceGuides=[dict(idProduct=pid, trend=5)])
        self.assertEqual(m.cardmarket({"006": self.card}, guide, old), old)
        guide.update(createdAt="2025-03-04")
        self.assertEqual(m.cardmarket({"006": self.card}, guide, old)[str(pid)]["trend"], 5)

    def test_single_writer_and_archive(self):
        with exclusive(self.path) as first:
            self.assertTrue(first)
            with exclusive(self.path) as second:
                self.assertFalse(second)
        with exclusive(self.path) as second:
            self.assertTrue(second)
        saved = {"006": {"PSA 10": {"date": "2025-01-03", "usd": 40}}}
        updates = {
            "006": {
                "PSA 10": {"date": "2025-01-01", "usd": 20},
                "PSA 9": {"date": "2025-01-02", "usd": 12},
            }
        }
        merged = merged_sales(saved, updates)
        self.assertEqual(merged["006"]["PSA 10"]["usd"], 40)
        self.assertEqual(merged["006"]["PSA 9"]["usd"], 12)
        self.assertNotIn("PSA 9", saved["006"])

    def test_rankings_use_available_quotes(self):
        cards = {"006": self.card, "199": dict(self.card, id="199")}
        quotes = {"006": {"PSA 10": dict(usd=50, asOf="2025-02-01")}}
        key = self.card["setKey"]
        self.assertEqual(live_rankings(cards, quotes, "source")[key]["coverage"], 1)
        quotes["199"] = {"PSA 10": dict(usd=200, asOf="2025-02-02")}
        result = live_rankings(cards, quotes, "source")[key]
        self.assertEqual([x["id"] for x in result["top"]], ["199", "006"])
        self.assertEqual(result["coverage"], 2)
        self.assertEqual(result["asOf"], "2025-02-02")

    @patch.dict("os.environ", {"PULLTICKER_PRICE_TRANSPORT": "rest"}, clear=True)
    def test_bad_field_does_not_block_queue(self):
        now = 1750000000
        self.db["checked"]["cm"] = now
        m.publish(self.path, self.db)
        cards = {"006": self.card, "007": dict(self.card, id="007", tcgId="999", number="007")}
        market = m.Market(cards, self.path)
        market.prioritize("006")
        client = MagicMock()
        response = client.get.return_value.__enter__.return_value
        response.json.side_effect = [
            dict(self.item, language=None),
            dict(self.item, name="Charizard ex #7", tcgplayer_id="999"),
        ]
        with (
            patch("pullticker.pricing.market.time.time", return_value=now),
            self.assertLogs(level="WARNING"),
        ):
            market.update(client)
        self.assertIn("pi:006", m.read_cache(self.path)["failed"])
        with patch("pullticker.pricing.market.time.time", return_value=now + 10):
            market.update(client)
        self.assertEqual(market.sales["007"]["PSA 10"]["usd"], 50)
