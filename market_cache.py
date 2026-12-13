# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""On-disk market cache and process lock, separate from the opening ledger."""

import fcntl
import json
from contextlib import contextmanager


@contextmanager
def exclusive(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.with_suffix(".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


def read_cache(path):
    db = {
        "checked": {},
        "failed": {},
        "prices": {},
        "sales": {},
        "pop": {},
        "guide": {},
        "requests": [],
    }
    if path.exists():
        db.update(json.loads(path.read_bytes()))
    return db


def publish(path, db):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(db, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
    temp.replace(path)


def merged_sales(seed, updates):
    sales = {key: v.copy() for key, v in seed.items()}
    for key, rows in updates.items():
        for level, row in rows.items():
            target = sales.setdefault(key, {})
            if row["date"] > target.get(level, {}).get("date", ""):
                target[level] = row
    return sales
