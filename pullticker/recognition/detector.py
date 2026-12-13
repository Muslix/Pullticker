# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Identify cards and measure their print from a single source stream."""

import cv2 as cv

from pullticker.cards import catalog
from pullticker.paths import DATA
from pullticker.recognition import centering
from pullticker.recognition.busfoil import spectral
from pullticker.recognition.finish import finish, track
from pullticker.recognition.printcheck import verify
from pullticker.recognition.scan import Matcher
from pullticker.recognition.tracking import Tracker, outline


class Detector:
    def __init__(self):
        if (DATA / "library/cards.faiss").exists():
            from pullticker.recognition.multi import GlobalMatcher

            self.matcher = GlobalMatcher()
        else:
            self.matcher = Matcher()
        self.matcher.enable_gpu()
        self.tracker = Tracker()
        self.cards, self.coverage = catalog.load(getattr(self.matcher, "refs", None))
        self.lookup = {catalog.player_id(n): n for n in self.matcher.paths}
        self.images = {key: self.matcher.paths[n] for key, n in self.lookup.items()}

    def reset(self, key):
        self.tracker.state.pop(key, None)
        track(key, 0, None, None, None)

    def match(self, original, key, t, confirmed=None, preferred_set=None):
        frame = cv.resize(original, (556, 540), interpolation=cv.INTER_AREA)
        img = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        locked = None if confirmed is None else self.lookup.get(confirmed, False)
        result, flow = self.tracker.detect(self.matcher, key, t, img, locked, preferred_set)
        score, num, matrix, h = result or (0, None, None, None)
        card = self.cards.get(catalog.player_id(num))
        mew = card and card["setKey"] == "sv03.5-en"
        path = self.matcher.paths.get(num)
        reflection = track(key, t, path if mew else None, frame, matrix) if key else None
        stamp = quality = None
        if card:
            if "Reverse Holo" in card["variants"]:
                if mew:
                    stamp = finish(img, matrix)
                elif card["setKey"] == "sm3-en":
                    reflection = {"spectral": spectral(frame, matrix, path)}
            ref = centering.reference(path)
            quality = centering.measure(
                original,
                matrix,
                score,
                card["gx"],
                h,
                num,
                preview=card["hit"],
                capture=(key, t),
                ref=ref,
            )
            quality["flow"] = flow
            outline(quality, matrix, h)
            quality["print"] = verify(original, card, result, ref)
        return dict(
            search=self.matcher.mode,
            card=card,
            points=score,
            stamp=stamp,
            reflection=reflection,
            quality=quality,
        )
