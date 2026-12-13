# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from pullticker.images import write_image
from pullticker.recognition import finish
from scripts.calibrate import calibrate


class FoilTests(unittest.TestCase):
    def test_optional_local_templates(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            target = root / "mew.npy"
            self.assertIsNone(finish.load_templates(target))
            rng = np.random.default_rng(199)
            files = []
            for n in range(4):
                files.append(root / f"{n}.png")
                write_image(files[-1], rng.integers(20, 240, (13, 32), dtype=np.uint8))
            calibrate(files, target)
            templates = finish.load_templates(target)
            with patch.object(finish, "templates", templates):
                for i, tile in enumerate(templates):
                    chip = np.zeros((85, 120), np.uint8)
                    chip[30:43, 12:44] = tile
                    self.assertAlmostEqual(finish.score(chip), 1 if i % 2 else -1, places=4)
