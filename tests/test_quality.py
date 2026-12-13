# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import unittest

import cv2 as cv
import numpy as np

from pullticker.recognition.centering import measure


def sample(offset=(0, 0), perspective=False):
    # The artwork does not move. Offset the physical cut around it.
    img = np.full((540, 556, 3), 34, np.uint8)
    x, y = 120, 60
    dx, dy = offset
    img[y - dy : y + 413 - dy, x - dx : x + 300 - dx] = 195
    img[y + 12 : y + 401, x + 12 : x + 288] = [70, 35, 110]
    rng = np.random.default_rng(42)
    img[y + 35 : y + 380, x + 35 : x + 265] = rng.integers(30, 200, (345, 230, 3), dtype=np.uint8)
    affine = np.float64([[1, 0, x], [0, 1, y]])
    H = None
    if perspective:
        src = np.float32([[120, 60], [420, 60], [420, 473], [120, 473]])
        dst = np.float32([[104, 54], [432, 84], [395, 488], [126, 452]])
        transform = cv.getPerspectiveTransform(src, dst)
        img = cv.warpPerspective(img, transform, (556, 540))
        H = transform @ np.vstack([affine, [0, 0, 1]])
    return img, affine, H


class QualityTests(unittest.TestCase):
    def test_offsets(self):
        for perspective in (True, False):
            for dx, dy in [(0, 0), (-3, 4), (4, -4)]:
                with self.subTest(perspective=perspective, dx=dx, dy=dy):
                    img, a, h = sample((dx, dy), perspective)
                    q = measure(img, a, 90, projective=h)
                    for key, expected in zip(
                        ["left", "right", "top", "bottom"], [12 + dx, 12 - dx, 12 + dy, 12 - dy]
                    ):
                        self.assertAlmostEqual(q[key], expected, delta=1)

    def test_missing_side(self):
        img, a, h = sample()
        img[:, :163] = 30
        self.assertNotIn("left", measure(img, a, 75))

    def test_blur(self):
        img, a, h = sample()
        q = measure(cv.GaussianBlur(img, (31, 31), 7), a, 75)
        self.assertIn("unscharf", q["reason"])

    def test_no_false_center(self):
        img, a, h = sample()
        for q in (measure(img, a, 10), measure(img, a * 0.45, 90)):
            self.assertNotIn("left", q)
            self.assertNotIn("photo", q)


if __name__ == "__main__":
    unittest.main()
