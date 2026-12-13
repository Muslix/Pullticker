# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from pullticker.engine import Engine
from pullticker.sessions import MissingSession
from tests.fixtures import catalog_fixture


class Persistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards, _ = catalog_fixture()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "openings.sqlite3"
        self.key = "live"
        self.start()

    def start(self):
        if hasattr(self, "engine"):
            self.engine.store.db.close()
        detector, market = Mock(), Mock()
        detector.cards, detector.coverage = self.cards, {}
        detector.match.return_value = dict(
            card=self.cards["001"], points=88, quality={}, search="CPU"
        )
        market.sales, market.pop = {}, {}
        self.engine = Engine(detector, market, self.path)
        self.addCleanup(self.engine.store.db.close)

    def action(self, op, **args):
        return self.engine.action(self.key, dict(op=op, **args))

    def populate(self):
        self.action("init", db=dict(unknown=[dict(id="missing", t=0)]))
        self.action("config", config=dict(set="x", product="y", cost="24.99", qty=2, packs=6))
        self.action("add", id="002", t=4)
        self.engine.process(None, 8, self.key)
        confirmed = self.engine.process(None, 8.1, self.key)
        return self.action("variant", key=confirmed["state"]["current"], variant="Reverse Holo")

    def test_running_player_after_restart(self):
        before = self.populate()
        self.start()
        self.assertIsNone(self.engine.state(self.key)["display"])
        after = self.engine.process(None, 8.2, self.key)["state"]
        for field in ("events", "manual", "unknown", "balance", "config", "rows"):
            self.assertEqual(after[field], before[field], field)
        self.assertEqual(after["balance"]["count"], 2)
        self.assertEqual(after["balance"]["spent"], 4998)
        replay = self.engine.process(None, 8.3, self.key)["state"]
        self.assertEqual(replay["rows"], before["rows"])
        self.assertEqual(replay["events"][0]["variant"], "Reverse Holo")

    def test_reload_clear_and_eviction(self):
        before = self.populate()
        for i in range(34):
            self.engine.action("other-" + str(i), dict(op="init"))
        self.assertNotIn(self.key, self.engine.sessions)
        self.assertEqual(self.action("init", db={})["balance"], before["balance"])
        self.action("clear")
        self.start()
        after = self.action("init", db=before)
        self.assertEqual(after["balance"]["count"], 0)
        self.assertEqual(after["balance"]["spent"], 4998)
        self.assertEqual(after["unknown"], [])

    def test_no_silent_recreation_or_write_failure(self):
        with self.assertRaises(MissingSession):
            self.engine.process(None, 8.2, self.key)
        with self.assertRaises(MissingSession):
            self.action("seek")
        before = self.populate()
        with patch.object(self.engine.store, "save", side_effect=sqlite3.OperationalError("full")):
            with self.assertRaises(sqlite3.OperationalError):
                self.action("clear")
        self.assertEqual(self.engine.state(self.key)["balance"], before["balance"])

    def test_idle_uses_real_time_not_video_position_or_polling(self):
        with patch("pullticker.sessions.time.monotonic", return_value=100):
            before = self.populate()
        with patch("pullticker.sessions.time.monotonic", return_value=101.4):
            self.assertEqual(self.engine.state(self.key)["display"]["id"], "001")
        with patch("pullticker.sessions.time.monotonic", return_value=101.6):
            state = self.engine.state(self.key)
            self.assertIsNone(state["display"])
            self.assertIsNone(state["current"])
            self.assertIsNone(state["active"])
            self.assertEqual(state["balance"], before["balance"])
            self.assertIsNone(self.engine.process(None, 8.2, self.key)["card"])
            self.assertEqual(self.engine.process(None, 8.3, self.key)["card"]["id"], "001")
