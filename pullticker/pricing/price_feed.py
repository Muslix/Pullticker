# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""One query per card, via the official PokeInvest MCP or REST endpoint."""

import json
import os
from datetime import timezone
from email.utils import parsedate_to_datetime

from pullticker.pricing.market_import import PI, import_one, matching

DAY = 86400
MIN_INTERVAL = 7


def retry_seconds(value, now):
    if value.isdigit():
        return int(value)
    try:
        until = parsedate_to_datetime(value)
        if until.tzinfo is None:
            until = until.replace(tzinfo=timezone.utc)
        return max(0, int(until.timestamp() - now) + 1)
    except (ValueError, TypeError, OverflowError):
        return 0


def rpc_result(response):
    mime = response.headers.get("Content-Type", "")
    if isinstance(mime, str) and mime.startswith("text/event-stream"):
        # MCP may reply with an event stream for this single request.
        parts = []
        message = None
        for line in response.iter_lines():
            if line.startswith(b"data:"):
                parts.append(line[5:].lstrip())
            elif not line and parts:
                candidate = json.loads(b"\n".join(parts))
                parts.clear()
                if candidate.get("id") == 1:
                    message = candidate
                    break
        if not message:
            raise ValueError("Keine MCP-Antwort")
    else:
        message = response.json()
    if message.get("id") != 1 or "result" not in message:
        raise ValueError("Ungültige MCP-Antwort")
    result = message["result"]
    if result.get("isError"):
        error = str(result.get("structuredContent") or result.get("content")).lower()
        if "no card matched" in error:
            return None
        raise ValueError("MCP-Abruf fehlgeschlagen")
    if "structuredContent" in result:
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


class Feed:
    def __init__(self):
        self.api_key = os.getenv("POKEINVEST_API_KEY")
        self.mode = os.getenv("PULLTICKER_PRICE_TRANSPORT", "rest" if self.api_key else "mcp")
        if self.mode not in ("mcp", "rest"):
            raise ValueError("Unbekannter Preiszugang")
        default = 300 if self.mode == "mcp" and not self.api_key else 50
        limit = max(0, int(os.getenv("PULLTICKER_DAILY_LIMIT", str(default))))
        self.limit = limit if self.api_key else min(limit, default)
        reserve = int(os.getenv("PULLTICKER_HIT_RESERVE", str(self.limit // 5)))
        self.reserve = min(self.limit, max(0, reserve))
        self.background = self.limit - self.reserve

    def when(self, db, now, urgent):
        stamps = db["requests"]
        budget = self.limit if urgent else self.background
        if not budget:
            return now + 3600
        ready = db["failed"].get("limit", 0) + 3600
        if len(stamps) >= budget:
            ready = max(ready, stamps[-budget] + DAY)
        if stamps:
            ready = max(ready, stamps[-1] + MIN_INTERVAL)
        if not urgent:
            ready = max(ready, db.get("lastBackground", 0) + DAY / budget)
        return ready

    def fetch(self, session, card, db):
        options = dict(timeout=(6, 15), allow_redirects=False)
        if self.mode == "mcp":
            query = (
                f"{card['original']} {card['number'].lstrip('0') or '0'} Pokemon {card['setName']}"
            )
            args = dict(name="get_card_prices", arguments=dict(card=query))
            headers = {"Accept": "application/json, text/event-stream"}
            if self.api_key:
                headers["Authorization"] = "Bearer " + self.api_key
            with session.post(
                PI + "/mcp",
                headers=headers,
                stream=True,
                json=dict(jsonrpc="2.0", id=1, method="tools/call", params=args),
                **options,
            ) as r:
                r.raise_for_status()
                payload = rpc_result(r)
                if payload is None:
                    return
        else:
            headers = {"X-API-Key": self.api_key} if self.api_key else {}
            with session.get(PI + "/api/prices/" + card["tcgId"], headers=headers, **options) as r:
                if r.status_code == 404:
                    return
                r.raise_for_status()
                payload = r.json()
        if not isinstance(payload, dict) or "tcgplayer_id" not in payload or "name" not in payload:
            raise ValueError("Unerwartete API-Antwort")
        if matching(card, payload):
            import_one(db, card, payload)
