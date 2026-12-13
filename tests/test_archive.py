# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import io
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from pullticker.source_archive import archive


class SourceOffer(unittest.TestCase):
    def test_only_listed_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "scripts").mkdir()
            (root / ".env").write_text("private")
            (root / "scripts/source-files.txt").write_text("example.py\nscripts/source-files.txt\n")
            file = root / "example.py"
            file.write_text("test")
            with ZipFile(io.BytesIO(archive(root))) as bundle:
                self.assertEqual(
                    bundle.namelist(),
                    ["Pullticker/example.py", "Pullticker/scripts/source-files.txt"],
                )
            file.rename(root / "original")
            try:
                file.symlink_to(root / ".env")
            except OSError as err:
                if getattr(err, "winerror", None) != 1314:
                    raise
                # Windows can require Developer Mode to create symbolic links.
                (root / "scripts/source-files.txt").write_text(
                    "../.env\nscripts/source-files.txt\n"
                )
            with self.assertRaises(ValueError):
                archive(root)
