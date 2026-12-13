# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""An upgrade must keep the original collection and saved openings visible."""

import tempfile
import unittest
from pathlib import Path

from pullticker.paths import data_directory


class DataDirectory(unittest.TestCase):
    def test_new_and_existing_installations(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            self.assertEqual(data_directory(root), root / "data")
            for marker in ("sessions/openings.sqlite3", "library/cards.faiss", "en.json"):
                with self.subTest(marker=marker):
                    path = root / marker
                    path.parent.mkdir(exist_ok=True)
                    path.touch()
                    self.assertEqual(data_directory(root), root)
                    self.assertEqual(data_directory(root, root / "custom"), root / "custom")
                    path.unlink()
