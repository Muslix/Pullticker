# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Measure recognition with moving generated textures, independent of anyone's footage."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from pullticker.recognition.detector import Detector
from pullticker.recognition.scan import Matcher
from tests.fixtures import catalog_fixture, texture


class SyntheticRecognition(unittest.TestCase):
    @patch("pullticker.recognition.detector.catalog.load")
    @patch("pullticker.recognition.detector.Matcher")
    def test_reference_path_is_shared_by_centering_and_foil(self, matcher, catalog):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            catalog.return_value = catalog_fixture()
            paths = {6: root / "first.webp", 1025: root / "second.webp"}
            matcher.return_value.paths = paths
            with patch("pullticker.recognition.detector.DATA", root):
                detector = Detector()
            for number, path in paths.items():
                image = texture(number)
                self.assertTrue(cv.imwrite(str(path), image))
                frame = np.full((540, 556), 20, np.uint8)
                frame[63:476, 120:420] = image
                pose = np.float64([[1, 0, 120], [0, 1, 63]])
                matcher.return_value.detect.return_value = 80, number, pose, None
                for t in (0, 0.1):
                    result = detector.match(cv.cvtColor(frame, cv.COLOR_GRAY2BGR), "fixture", t)
                    self.assertEqual(detector.images[result["card"]["id"]], path)
                    self.assertIsNotNone(result["reflection"])
                detector.reset("fixture")

    def test_motion_and_unknown(self):
        images = [texture(key) for key in (1, 2, 6)]
        matcher = Matcher.__new__(Matcher)
        from pullticker.recognition.scan import features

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
