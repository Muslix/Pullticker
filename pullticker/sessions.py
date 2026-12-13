# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""One durable opening per input. Only the ledger is stored, never frames."""

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from pullticker.opening import Opening

NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
IDLE_SECONDS = 1.5


class MissingSession(Exception):
    pass


@dataclass
class Session:
    opening: Opening
    version: int = 0
    saved: str = ""
    last_frame: float | None = None
    recording: str | None = None

    def idle(self):
        return self.last_frame is not None and time.monotonic() - self.last_frame >= IDLE_SECONDS

    def snapshot(self):
        state = self.opening.snapshot()
        if self.idle():
            state.update(display=None, active=None, current=None, notice="")
        return state


class SessionStore:
    """Engine serializes access. Detect conflicting writes by other processes."""

    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS openings (name TEXT PRIMARY KEY, version INTEGER NOT NULL,"
            " data TEXT NOT NULL, updated INTEGER NOT NULL)"
        )

    def load(self, name, cards, create=False):
        if not NAME.fullmatch(name):
            raise ValueError("Ungültiger Sitzungsname")
        row = self.db.execute("SELECT version,data FROM openings WHERE name=?", (name,)).fetchone()
        opening = Opening(cards)
        if row:
            data = json.loads(row[1])
            if not all(isinstance(data[k], list) for k in ("events", "manual", "unknown")):
                raise ValueError("Ungültige Sitzungsdaten")
            opening.restore(data)
            opening.snapshot()  # Recompute pack numbers before the first manual edit.
            return Session(opening, row[0], row[1], recording=data.get("recording"))
        if not create:
            raise MissingSession(name)
        return Session(opening)

    def save(self, name, session):
        opening = session.opening
        payload = {k: getattr(opening, k) for k in ("events", "manual", "unknown", "config")}
        if session.recording:
            payload["recording"] = session.recording
        data = json.dumps(
            payload,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        if session.saved == data:
            return
        with self.db:
            if session.version == 0:
                self.db.execute("INSERT INTO openings VALUES (?,1,?,unixepoch())", (name, data))
            else:
                result = self.db.execute(
                    "UPDATE openings SET version=version+1, data=?, updated=unixepoch()"
                    " WHERE name=? AND version=?",
                    (data, name, session.version),
                )
                if result.rowcount != 1:
                    raise RuntimeError("Die Sitzung wurde zwischenzeitlich geändert")
        session.version += 1
        session.saved = data
