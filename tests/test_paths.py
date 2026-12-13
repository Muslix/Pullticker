# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Local storage and starter downloads."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import faiss as fa
import numpy as np

from pullticker.cards.build_index import load_index, save_index
from pullticker.cards.library import set_ids
from pullticker.cards.sync import sync
from pullticker.paths import data_directory


class DataDirectory(unittest.TestCase):
    def test_set_selection_is_additive(self):
        starter = {"sm3-en", "sv03.5-en"}
        available = starter | {"sm3-de", "sv03.5-de", "base1-en"}
        self.assertEqual(set_ids(["sv03.5-de"], available, []), starter | {"sv03.5-de"})
        self.assertEqual(set_ids(["de"], available, []), available - {"base1-en"})
        self.assertEqual(
            set_ids(["sm3-de"], available, ["de-sv03.5-026"]), available - {"base1-en"}
        )
        self.assertEqual(set_ids(None, available, []), available)
        with self.assertRaisesRegex(ValueError, "base1-de"):
            set_ids(["base1-de"], available, [])

    def test_non_ascii_index_path(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "Kärtchen 日本.faiss"
            index = fa.IndexFlatL2(3)
            index.add(np.eye(3, dtype="f"))
            save_index(index, path)
            self.assertEqual(load_index(path).ntotal, 3)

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
