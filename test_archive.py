# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from source_archive import archive


class SourceOffer(unittest.TestCase):
    def test_only_listed_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / ".env").write_text("private")
            (root / "SOURCE_FILES").write_text("SOURCE_FILES\nexample.py\n")
            file = root / "example.py"
            file.write_text("test")
            with ZipFile(io.BytesIO(archive(root))) as bundle:
                self.assertEqual(
                    bundle.namelist(), ["Pullticker/SOURCE_FILES", "Pullticker/example.py"]
                )
            file.rename(root / "original")
            file.symlink_to(root / ".env")
            with self.assertRaises(ValueError):
                archive(root)
