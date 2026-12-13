# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""No web dependencies. An embedding supplies frames and a monotonic media time."""

import json
import os
import threading
import time
from collections import OrderedDict
from pathlib import Path

import cv2 as cv

import catalog
import centering
from busfoil import spectral
from finish import finish, track
from market import Market
from opening import seconds
from sessions import SessionStore
from printcheck import verify
from scan import Matcher, features
from sources import crop
from tracking import Tracker, outline


class Detector:
    def __init__(self):
        if Path("library/cards.faiss").exists():
            from multi import GlobalMatcher

            self.matcher = GlobalMatcher()
            if os.getenv("PULLTICKER_GPU", "auto") != "0" and Path("libsearch.so").exists():
                self.matcher.enable_gpu()
        else:
            self.matcher = Matcher()
        self.tracker = Tracker()
        self.cards, self.coverage = catalog.load(getattr(self.matcher, "refs", None))
        centering.paths = getattr(self.matcher, "paths", {})
        self.images = {catalog.player_id(n): p for n, p in centering.paths.items()}
        if not self.images:
            self.images = {
                catalog.player_id(catalog.number(r)): catalog.path(r)
                for r, *_ in catalog.local_rows()
            }
        self.lookup = (
            {catalog.player_id(n): n for n in self.matcher.paths}
            if centering.paths
            else {
                catalog.player_id(catalog.number(r)): catalog.number(r)
                for r, *_ in catalog.local_rows()
            }
        )

    def reset(self, key):
        self.tracker.state.pop(key, None)
        track(key, 0, None, None, None)

    def match(self, original, key, t, confirmed=None):
        frame = cv.resize(original, (556, 540), interpolation=cv.INTER_AREA)
        img = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        locked = None if confirmed is None else self.lookup.get(confirmed, False)
        result, flow = self.tracker.detect(self.matcher, key, t, img, locked)
        score, num, matrix, h = result or (0, None, None, None)
        card = self.cards.get(catalog.player_id(num))
        mew = card and card["setKey"] == "sv03.5-en"
        reflection = track(key, t, num if mew else None, frame, matrix) if key else None
        stamp = quality = None
        if card:
            if "Reverse Holo" in card["variants"]:
                if mew:
                    stamp = finish(img, matrix)
                elif card["setKey"] == "sm3-en":
                    reflection = {"spectral": spectral(frame, matrix, int(card["number"]))}
            quality = centering.measure(
                original, matrix, score, card["gx"], h, num, preview=card["hit"], capture=(key, t)
            )
            quality["flow"] = flow
            outline(quality, matrix, h)
            quality["print"] = verify(original, card, result, centering.reference(num))
        mode = "CPU"
        if getattr(self.matcher, "gpu", None):
            mode = "GPU" if self.matcher.extract is features else "CV-CUDA"
        return dict(
            search=mode,
            card=card,
            points=score,
            stamp=stamp,
            reflection=reflection,
            quality=quality,
        )


class Engine:
    def __init__(self, detector=None, market=None, db_path="sessions/openings.sqlite3"):
        self.detector = detector or Detector()
        self.cards = self.detector.cards
        self.market = market or Market(self.cards)
        self.lock = threading.RLock()
        self.sessions = OrderedDict()
        self.store = SessionStore(db_path)
        self.products = json.loads(Path("products.json").read_text())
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

    def action(self, key, command):
        with self.lock:
            op = command["op"]
            session = self.session(key, create=op == "init")
            if op == "init" and session.version:
                return session.snapshot()
            if op in ("init", "clear", "seek"):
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
                observation = self.detector.match(frame, key, t, opening.active or "-")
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
