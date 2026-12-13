# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Local storage and starter downloads."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pullticker.cards.sync import sync
from pullticker.paths import data_directory


class DataDirectory(unittest.TestCase):
    def test_data_directory_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "en.json").touch()
            self.assertEqual(data_directory(root), root / "data")
            self.assertEqual(data_directory(root, root / "custom"), root / "custom")

    def test_incomplete_download_never_reports_success(self):
        with tempfile.TemporaryDirectory() as d, patch("pullticker.cards.sync.fetch"):
            with self.assertRaisesRegex(RuntimeError, "de.json"):
                sync(Path(d), "sample")
            (Path(d) / "de.json").write_text("{}")
            with self.assertRaisesRegex(RuntimeError, "en.json"):
                sync(Path(d), "sample")
