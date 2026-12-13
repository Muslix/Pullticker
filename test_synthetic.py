# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Measure recognition with moving generated textures, independent of anyone's footage."""

import unittest

import cv2 as cv
import numpy as np

from fixtures import texture
from scan import Matcher


class SyntheticRecognition(unittest.TestCase):
    def test_motion_and_unknown(self):
        images = [texture(key) for key in (1, 2, 6)]
        matcher = Matcher.__new__(Matcher)
        from scan import features

        vectors = [features(image) for image in images]
        matcher.pts = np.vstack([pts for pts, _ in vectors])
        matcher.labels = np.repeat([1, 2, 6], [len(pts) for pts, _ in vectors])
        matcher.index = cv.flann_Index(
            np.vstack([d for _, d in vectors]), dict(algorithm=1, trees=4)
        )
        for index, key in enumerate((1, 2, 6)):
            for offset in (0, 10, 20):
                frame = np.full((540, 556), 30, np.uint8)
                frame[63:476, 120 + offset : 420 + offset] = images[index]
                jpeg = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 90])[1]
                result = matcher.detect(cv.imdecode(jpeg, 0))
                self.assertEqual(result[1], key)
        self.assertIsNone(matcher.detect(np.zeros((540, 556), np.uint8)))
