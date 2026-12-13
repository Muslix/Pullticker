# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Keep local data separate from the application and its downloadable source."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def data_directory(root, override=None):
    if override:
        return Path(override).expanduser().resolve()
    return root / "data"


DATA = data_directory(ROOT, os.getenv("PULLTICKER_DATA"))
