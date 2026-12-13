# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Keep generated data separate from source while retaining existing installations."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def data_directory(root, override=None):
    if override:
        return Path(override).expanduser().resolve()
    if (root / "data/en.json").is_file():
        return root / "data"
    # Existing installations may contain a partially downloaded collection.
    legacy = (
        "en.json",
        "library/cards.faiss",
        "sessions/openings.sqlite3",
        ".cache/market.json",
        "calibration/mew.npy",
        ".local/sales.json",
        ".local/ranks.json",
        "market-sales.csv",
    )
    if any((root / marker).is_file() for marker in legacy):
        return root
    return root / "data"


DATA = data_directory(ROOT, os.getenv("PULLTICKER_DATA"))
