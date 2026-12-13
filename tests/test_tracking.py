# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import unittest
from unittest.mock import Mock

import numpy as np

from pullticker.recognition.multi import GlobalMatcher
from pullticker.recognition.printcheck import read_number, unit
from pullticker.recognition.tracking import Tracker, outline
from tests.fixtures import texture


def photo(n, delta=0):
    ref = texture(n)
    im = np.full((540, 556), 30, np.uint8)
    im[54:467, 100 + delta : 400 + delta] = ref
    return im, ref, (75, n + 1000, np.float64([[1, 0, 100 + delta], [0, 1, 54]]), None)


class Tests(unittest.TestCase):
    def test_motion_cut_and_expiration(self):
        im, _, full = photo(25)
        m = Mock()
        m.detect.return_value = full
        track = Tracker()
        for t in (0, 0.1):
            self.assertFalse(track.detect(m, "tab", t, im)[1])
        moved = photo(25, 6)[0]
        result, flow = track.detect(m, "tab", 0.2, moved, 1025)
        self.assertTrue(flow)
        self.assertAlmostEqual(result[2][0, 2], 106, delta=0.7)
        self.assertFalse(track.detect(m, "other", 0.25, moved)[1])
        self.assertFalse(track.detect(m, "tab", 0.3, moved, 1080)[1])
        m.detect.return_value = None
        self.assertEqual(track.detect(m, "tab", 0.4, photo(80)[0]), (None, False))
        self.assertFalse(track.detect(m, "other", 7, im)[1])
        self.assertFalse(track.detect(m, "other", 1, im)[1])

    def test_refresh(self):
        im, _, full = photo(25)
        m = Mock()
        m.detect.return_value = full
        track = Tracker()
        flags = [track.detect(m, "p", i / 10, im)[1] for i in range(8)]
        self.assertEqual(flags, [False, False, True, True, True, True, True, False])

    def test_read_independently(self):
        rng = np.random.default_rng(42)
        labels = ["25", "80", "101"]
        numbers = rng.integers(30, 220, (3, 12, 30), dtype=np.uint8)
        logo = rng.integers(30, 220, (14, 24), dtype=np.uint8)
        bank = (labels, ((30, 764, 24, 14), (70, 766, 30, 12)), [logo] * 3, numbers, unit(numbers))
        for i, label in enumerate(labels):
            footer = np.zeros((92, 600), np.uint8)
            footer[30:44, 30:54] = logo
            footer[32:44, 70:100] = numbers[i]
            self.assertEqual(read_number(footer, bank, 0)["read"], label)
            footer[32:44, 70:100] = 0
            self.assertNotIn("read", read_number(footer, bank, 0))

    def test_outline(self):
        q = {"guides": {"top": [18, 26]}}
        outline(q, photo(25)[2][2], None)
        self.assertEqual(q["quad"][0], [100, 56])
        self.assertFalse(q["allEdges"])


class Reprints(unittest.TestCase):
    def setUp(self):
        self.matcher = GlobalMatcher.__new__(GlobalMatcher)
        self.matcher.records = {
            1: ["EN", "sv", "one", "one-1", "1", "Example"],
            2: ["EN", "sv", "two", "two-2", "2", "Example"],
        }
        self.matcher.print_score = Mock(return_value=0)
        self.matcher.footer_score = Mock(return_value=0)
        self.matcher.same_art = Mock(return_value=True)
        self.a, self.b = (90, 1), (88, 2)

    def choose(self, selection=None):
        return self.matcher.select_print(None, [self.a, self.b], selection)

    def test_preference_only_breaks_real_ties(self):
        self.assertIsNone(self.choose())
        self.assertIsNone(self.choose("two-de"))
        self.assertEqual(self.choose("two-en"), self.b)
        self.matcher.same_art.return_value = False
        self.assertIsNone(self.choose("two-en"))
        self.matcher.same_art.return_value = True
        self.b = (68, 2)
        self.assertEqual(self.choose("two-en"), self.a)
        self.b = (26, 2)
        self.assertEqual(self.choose("two-en"), self.a)

    def test_print_beats_wrong_purchase(self):
        self.matcher.print_score.side_effect = [0.35, 0.86]
        self.assertEqual(self.choose("one-en"), self.b)
        self.matcher.print_score.side_effect = [0, 0]
        self.matcher.footer_score.side_effect = [0.91, 0.62]
        self.assertEqual(self.choose(), self.a)
