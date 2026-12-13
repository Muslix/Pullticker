# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import unittest

import numpy as np

from pullticker.recognition.fusion import combine, inspect, retain


class TestFusion(unittest.TestCase):
    def setUp(self):
        self.im = np.random.default_rng(42).integers(20, 225, (340, 240, 3), dtype=np.uint8)

    def test_reflection(self):
        damaged = self.im.copy()
        damaged[100:220, 70:180] = 255
        result, labels = combine([damaged, self.im, self.im])
        self.assertTrue(np.all(labels[130:190, 100:150] != 0))
        np.testing.assert_array_equal(result[130:190, 100:150], self.im[130:190, 100:150])

    def test_isolation(self):
        a, b, c, d, e, f = [
            retain(self.im, *args)
            for args in [
                ("a", 1, 0),
                ("b", 1, 0.2),
                ("a", 2, 0.4),
                ("a", 1, 30),
                ("a", 1, 0.6),
                ("a", 1, 0.9),
            ]
        ]
        report = inspect([a, b, c, d, e, f, a])
        self.assertEqual(report["times"], [0, 0.6, 0.9])
        self.assertIn("composite", report)
        self.assertIsNone(inspect(["expired", a]))
