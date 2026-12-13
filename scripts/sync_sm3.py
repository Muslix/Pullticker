# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Refresh just the second starter set."""

from pullticker.cards.sync import sync
from pullticker.paths import DATA

if __name__ == "__main__":
    sync(DATA / "sm3", "sm3")
