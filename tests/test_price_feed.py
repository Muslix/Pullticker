# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from pullticker.pricing import market as m
from pullticker.pricing.price_feed import DAY, Feed, retry_seconds, rpc_result


@patch.dict(os.environ, {}, clear=True)
class Pace(unittest.TestCase):
    def test_limit_and_delay(self):
        feed = Feed()
        self.assertEqual((feed.mode, feed.limit, feed.reserve), ("mcp", 300, 60))
        now = 1750000000
        db = {"failed": {}, "requests": [now], "lastBackground": now}
        self.assertEqual(feed.when(db, now, False), now + 360)
        self.assertEqual(feed.when(db, now, True), now + 7)
        db["requests"] = [now] * 240
        self.assertEqual(feed.when(db, now, False), now + DAY)
        self.assertEqual(feed.when(db, now, True), now + 7)
        db["requests"] = [now] * 300
        self.assertEqual(feed.when(db, now, True), now + DAY)
        self.assertEqual(retry_seconds("Thu, 01 Jan 1970 01:00:00 GMT", 0), 3601)
        os.environ.update(PULLTICKER_PRICE_TRANSPORT="rest", PULLTICKER_DAILY_LIMIT="999")
        self.assertEqual(Feed().limit, 50)

    def test_mcp_event(self):
        event = MagicMock()
        event.headers = {"Content-Type": "text/event-stream; charset=utf-8"}
        event.iter_lines.return_value = [
            b": ping",
            b"",
            b'data: {"id":1,"result":{"structuredContent":{"name":"x"}}}',
            b"",
        ]
        self.assertEqual(rpc_result(event), {"name": "x"})

    def test_hit_reservation_survives_restart(self):
        cards = {
            str(i): dict(
                id=str(i),
                tcgId=str(i),
                lang="EN",
                number=str(i),
                original="Example",
                setName="Test",
                setKey="test",
                price=i,
                hit=i > 1,
                cmId=None,
            )
            for i in range(1, 5)
        }
        now = 1750000000
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cache.json"
            db = m.read_cache(path)
            db["requests"] = [now - 120] * 240
            db["checked"]["cm"] = now
            db["failed"]["limit"] = now
            m.publish(path, db)
            session = MagicMock()
            response = session.post.return_value.__enter__.return_value
            response.headers = {"Content-Type": "application/json"}
            card = dict(
                name="Example #2",
                currency="USD",
                tcgplayer_id="2",
                ungraded=None,
                graded=[
                    dict(grade="10", grader="PSA", newest_sale=dict(date="2025-01-03", usd=18))
                ],
                population=dict(psa_total=90),
            )
            response.json.return_value = dict(id=1, result=dict(structuredContent=card))
            with patch("pullticker.pricing.market.time.time", return_value=now):
                market = m.Market(cards, path)
                market.prioritize("1")
                market.prioritize("2")
                market.prioritize("2")
                market.update(session)
                session.post.assert_not_called()
            with patch("pullticker.pricing.market.time.time", return_value=now + 3601):
                market = m.Market(cards, path)
                market.update(session)
                market.update(session)
                session.post.assert_called_once()
                self.assertEqual(
                    session.post.call_args.kwargs["json"]["params"]["arguments"]["card"],
                    "Example 2 Pokemon Test",
                )
                self.assertEqual(market.sales["2"]["PSA 10"]["usd"], 18)
                self.assertEqual(market.pop["2"]["psa_total"], 90)
                self.assertNotIn("2", market.pending)
                self.assertIn("1", market.pending)
