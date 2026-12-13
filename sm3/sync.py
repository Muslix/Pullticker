# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Compatibility command for the original BUS import."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sync import sync

if __name__ == "__main__":
    sync(Path(__file__).resolve().parent, "sm3")
