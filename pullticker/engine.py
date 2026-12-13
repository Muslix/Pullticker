# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""No web dependencies. An embedding supplies frames and a monotonic media time."""

import json
import re
import threading
import time
from collections import OrderedDict
from pathlib import Path

from pullticker.opening import seconds
from pullticker.paths import DATA
from pullticker.pricing.market import Market
from pullticker.recognition.detector import Detector
from pullticker.sessions import SessionStore
from pullticker.sources import crop


class Engine:
    def __init__(self, detector=None, market=None, db_path=DATA / "sessions/openings.sqlite3"):
        self.detector = detector or Detector()
        self.cards = self.detector.cards
        self.market = market or Market(self.cards)
        self.lock = threading.RLock()
        self.sessions = OrderedDict()
        self.store = SessionStore(db_path)
        self.products = json.loads((Path(__file__).parent / "cards/products.json").read_bytes())
        for key, item in self.detector.coverage.items():
            self.products.setdefault(
                key, dict(name=item["name"], products={"Einzelbooster": 1, "Andere Einheit": None})
            )

    def session(self, key, create=False):
        if key not in self.sessions:
            session = self.store.load(key, self.cards, create)
            if len(self.sessions) >= 32:
                old, _ = self.sessions.popitem(last=False)
                self.detector.reset(old)
            self.sessions[key] = session
        self.sessions.move_to_end(key)
        return self.sessions[key]

    def save(self, key, session):
        try:
            self.store.save(key, session)
        except Exception:
            # Never serve a change that couldn't be committed.
            self.sessions.pop(key, None)
            self.detector.reset(key)
            raise

    def state(self, key):
        with self.lock:
            return self.session(key).snapshot()

    def recording(self, key, fingerprint):
        """Keep the first recording in its prepared session and isolate subsequent files."""
        if not isinstance(fingerprint, str) or not re.fullmatch("[a-f0-9]{48}", fingerprint):
            raise ValueError("Ungültige Aufnahme")
        session = self.session(key, create=True)
        if session.recording and session.recording != fingerprint:
            key = "file-" + fingerprint
            session = self.session(key, create=True)
        if session.recording and session.recording != fingerprint:
            raise ValueError("Diese Sitzung gehört zu einer anderen Aufnahme")
        self.detector.reset(key)
        session.opening.reset()
        session.recording = fingerprint
        self.save(key, session)
        return dict(player=key, state=session.snapshot())

    def action(self, key, command):
        with self.lock:
            op = command["op"]
            if op == "recording":
                return self.recording(key, command["fingerprint"])
            session = self.session(key, create=op == "init")
            if op == "init" and session.version:
                return session.snapshot()
            if op in ("init", "clear", "seek", "config"):
                self.detector.reset(key)
            session.opening.action(command)
            if op != "seek":
                self.save(key, session)
            return session.snapshot()

    def process(self, frame, t, key, roi=None, raw=False):
        """BGR full frame with ROI, or an already cropped browser frame."""
        start = time.perf_counter()
        t = seconds(t)
        if roi is not None:
            frame = crop(frame, roi)
        with self.lock:
            if raw:
                result = self.detector.match(frame, "raw:" + key, t)
            else:
                session = self.session(key, create=roi is not None)
                opening = session.opening
                if session.idle() or t < opening.last:
                    self.detector.reset(key)
                    opening.reset()
                observation = self.detector.match(
                    frame,
                    key,
                    t,
                    opening.active or "-",
                    preferred_set=(opening.config or {}).get("set"),
                )
                previous = opening.active
                result = opening.feed(t, observation)
                session.last_frame = time.monotonic()
                if result["samples"] or not session.version:
                    self.save(key, session)
                if opening.active and previous != opening.active:
                    self.market.prioritize(opening.active)
                result["search"] = observation["search"]
                if opening.active:
                    sale_key = opening.active + (
                        "#reverse" if opening.current["variant"] == "Reverse Holo" else ""
                    )
                    result["sales"] = self.market.sales.get(sale_key, {})
                    result["population"] = self.market.pop.get(sale_key, {})
            result["ms"] = round(1000 * (time.perf_counter() - start))
            return result
