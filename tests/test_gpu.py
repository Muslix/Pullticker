# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Exercise both fallback paths on CI machines without a GPU."""

import os
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

from pullticker.recognition.multi import GlobalMatcher
from pullticker.recognition.scan import Matcher
from scripts.bootstrap import has_cuda


class Acceleration(unittest.TestCase):
    @patch.dict(os.environ, {"PULLTICKER_GPU": "0"})
    def test_explicit_cpu(self):
        self.assertFalse(has_cuda())
        for cls in (Matcher, GlobalMatcher):
            matcher = cls.__new__(cls)
            matcher.make_gpu = Mock()
            matcher.enable_gpu()
            matcher.make_gpu.assert_not_called()
            self.assertEqual(matcher.mode, "CPU")

    @patch.dict(os.environ, {"PULLTICKER_GPU": "auto"})
    @patch.dict(sys.modules, {"pullticker.recognition.gpu_features": None})
    def test_search_does_not_need_gpu_sift(self):
        for cls in (Matcher, GlobalMatcher):
            matcher = cls.__new__(cls)
            matcher.make_gpu = Mock()
            matcher.enable_gpu()
            self.assertEqual(matcher.compute, {"search": "GPU", "features": "CPU"})

    def test_sift_failure_retries_same_frame_on_cpu(self):
        matcher = Matcher.__new__(Matcher)
        matcher.gpu = Mock()
        matcher.gpu_extract = Mock(side_effect=RuntimeError("SIFT unavailable"))
        with self.assertLogs(level="WARNING"):
            self.assertIsNone(matcher.detect(np.zeros((64, 64), dtype="u1")))
        self.assertEqual(matcher.mode, "GPU")
        matcher.gpu.search.assert_not_called()

    def test_gpu_failure_retries_same_descriptors(self):
        for cls, k in ((Matcher, 2), (GlobalMatcher, 5)):
            matcher = cls.__new__(cls)
            matcher.gpu_extract = Mock(return_value=(np.zeros((1, 2)), np.zeros((1, 128))))
            matcher.gpu = Mock()
            matcher.gpu.search.side_effect = OSError("GPU offline")
            matcher.index = Mock()
            matcher.labels = np.array([1])
            empty = np.ones((1, k), dtype="i")
            cpu = matcher.index.knnSearch if k == 2 else matcher.index.search
            cpu.return_value = (empty, empty)
            with self.assertLogs(level="WARNING"):
                self.assertIsNone(matcher.detect(None))
            cpu.assert_called_once()
            self.assertEqual(matcher.mode, "CV-CUDA/CPU")
