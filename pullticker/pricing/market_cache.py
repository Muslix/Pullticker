# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""On-disk market cache and process lock, separate from the opening ledger."""

import json
import os
from contextlib import contextmanager

if os.name == "nt":
    import msvcrt
else:
    import fcntl


@contextmanager
def exclusive(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (BlockingIOError, PermissionError):
            yield False
        else:
            try:
                yield True
            finally:
                if os.name == "nt":
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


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
    temp.write_text(
        json.dumps(db, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8"
    )
    temp.replace(path)


def merged_sales(seed, updates):
    sales = {key: v.copy() for key, v in seed.items()}
    for key, rows in updates.items():
        for level, row in rows.items():
            target = sales.setdefault(key, {})
            if row["date"] > target.get(level, {}).get("date", ""):
                target[level] = row
    return sales
