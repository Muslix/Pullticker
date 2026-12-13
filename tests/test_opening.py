# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import unittest
from unittest.mock import Mock

import numpy as np

from pullticker.engine import Engine
from pullticker.opening import Opening
from pullticker.sources import crop
from tests.fixtures import catalog_fixture


class OpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards, _ = catalog_fixture()

    def setUp(self):
        self.opening = Opening(self.cards)

    def feed(self, t, key="001", points=90, flow=False, read=None, stamp=None):
        p = dict(title=0.9, symbol=0.9, strength=0.9, margin=0.05, read=read)
        return self.opening.feed(
            t,
            dict(
                card=self.opening.cards.get(key),
                points=points,
                quality=dict(flow=flow, print=p),
                stamp=stamp,
            ),
        )

    def test_reprint_context_is_short_lived_and_scoped_to_one_pack(self):
        for t, key in [(0, "001"), (0.6, "002")]:
            self.assertIsNone(self.opening.preferred_set(t))
            self.feed(t, key)
            self.feed(t + 0.1, key)
        self.assertEqual(self.opening.preferred_set(1), "sv03.5-en")
        self.assertIsNone(self.opening.preferred_set(2))
        self.opening.action(dict(op="remove", key=self.opening.events[0]["key"]))
        self.assertIsNone(self.opening.preferred_set(1))
        self.opening.action(dict(op="seek"))
        self.assertIsNone(self.opening.preferred_set(1))
        self.opening.config = {"set": "sm3-en"}
        self.assertEqual(self.opening.preferred_set(1), "sm3-en")

    def test_hits(self):
        normal_ex = [
            c
            for c in self.cards.values()
            if c["setKey"] == "sv03.5-en"
            and int(c["number"]) <= 165
            and c["original"].endswith(" ex")
        ]
        self.assertEqual(len(normal_ex), 12)
        self.assertTrue(all(c["hit"] for c in normal_ex))
        self.assertTrue(self.cards["BUS-025"]["hit"])

    def test_older_counted_event_keeps_its_place(self):
        cards, _ = catalog_fixture()
        cards["001"].update(hit=True, price=10.01)
        opening = Opening(cards)
        opening.restore({"events": [{"id": "001", "t": 1, "reason": "Gezählt"}]})
        self.assertEqual(opening.snapshot()["balance"]["count"], 1)
        self.assertFalse(opening.events[0]["hit"])

    def test_independent_and_expiry(self):
        self.assertIsNone(self.feed(0)["card"])
        self.assertIsNone(self.feed(0.1, flow=True)["card"])
        self.assertEqual(self.feed(0.2)["card"]["id"], "001")
        self.assertEqual(self.feed(1, None)["card"]["id"], "001")
        self.assertIsNone(self.feed(1.5, None)["card"])
        self.assertIsNone(self.feed(1.6)["card"])
        self.assertIsNone(self.feed(1.6)["card"])
        self.assertIsNone(self.feed(0.1)["card"])

    def test_weak_and_gap(self):
        for i in range(2):
            self.assertIsNone(self.feed(i / 10, points=14)["card"])
        self.assertEqual(self.feed(0.2, points=14)["card"]["id"], "001")
        self.feed(0.7, "002")
        self.feed(0.8, None)
        self.assertEqual(self.feed(0.9, "002")["card"]["id"], "001")
        self.assertEqual(self.feed(1, "002")["card"]["id"], "002")

    def test_energy_needs_print(self):
        self.opening.cards = {
            **self.cards,
            "energy": dict(self.cards["006"], id="energy", energyProof=True),
        }
        for i in range(5):
            self.assertIsNone(self.feed(i / 10, "energy", read="004")["card"])
        self.opening.reset()
        for i in range(2):
            self.assertIsNone(self.feed(i / 10, "energy", read="006")["card"])
        self.assertEqual(self.feed(0.2, "energy", read="006")["card"]["id"], "energy")

    def test_packs_recap_replay_balance(self):
        for t, key in [
            (1, "001"),
            (2, "002"),
            (3, "199"),
            (4, "199"),
            (14, "199"),
            (600, "001"),
            (601, "002"),
            (602, "199"),
            (900, "166"),
            (901, "199"),
        ]:
            self.feed(t, key)
            result = self.feed(t + 0.1, key)
        self.assertEqual(result["state"]["balance"]["count"], 6)
        self.assertEqual(result["state"]["balance"]["packs"], 2)
        self.assertEqual(result["state"]["notice"], "Bereits gezählt")
        self.opening.action(dict(op="seek"))
        self.feed(3, "199")
        self.assertEqual(self.feed(3.1, "199")["state"]["balance"]["count"], 6)

    def test_overrides_and_storage(self):
        self.feed(0, stamp=0.8)
        row = self.feed(0.1, stamp=0.8)["state"]["events"][0]
        self.assertEqual(row["variant"], "Reverse Holo")
        self.opening.action(dict(op="variant", key=row["key"], variant="Normal"))
        self.feed(0.2, stamp=0.97)
        self.assertEqual(row["variant"], "Normal")
        state = self.opening.action(
            dict(op="config", config=dict(cost="12.55", qty=2, packs=6, set="test", product="test"))
        )
        self.assertEqual(state["balance"]["spent"], 2510)
        state["events"].append(dict(id="missing", t=1))
        restored = Opening(self.cards)
        snap = restored.action(dict(op="init", db=state))
        self.assertEqual(len(snap["unknown"]), 1)
        self.assertEqual(snap["balance"]["count"], 1)
        snap = restored.action(dict(op="remove", key=row["key"]))
        self.assertEqual(snap["balance"]["difference"], -2510)
        snap = restored.action(dict(op="add", id="001", t=2))
        self.assertGreater(snap["balance"]["difference"], -2510)
        self.assertEqual(restored.action(dict(op="clear"))["balance"]["spent"], 2510)

    def test_input_adapter(self):
        detector, market = Mock(), Mock()
        detector.cards = self.cards
        detector.coverage = {}
        detector.match.return_value = dict(
            card=self.cards["006"], points=80, quality={}, search="CPU"
        )
        market.sales, market.pop = {}, {}
        engine = Engine(detector, market, ":memory:")
        self.addCleanup(engine.store.db.close)
        bgr = np.zeros((800, 1280, 3), np.uint8)
        self.assertIsNone(engine.process(bgr, 0, "a", "burning")["card"])
        self.assertEqual(detector.match.call_args.args[0].shape, (720, 742, 3))
        self.assertIsNone(engine.process(bgr, 0.1, "b", "opening")["card"])
        self.assertEqual(engine.process(bgr, 0.1, "a", "full")["card"]["id"], "006")
        market.prioritize.assert_called_once_with("006")
        with self.assertRaises(ValueError):
            crop(bgr, dict(x=0.9, y=0.1, width=0.2, height=0.5))
        with self.assertRaises(ValueError):
            engine.process(bgr, float("nan"), "a", "full")
