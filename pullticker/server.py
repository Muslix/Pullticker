# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Loopback HTTP adapter. Importing this module never starts the service."""

import errno
import gzip
import json
import logging
import os
import re
import socket
import threading
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

import cv2 as cv
import numpy as np

from pullticker.cards.library import inventory_day, rows
from pullticker.engine import Engine
from pullticker.obs_control import ObsControl
from pullticker.paths import DATA, ROOT, WEB
from pullticker.pricing.reports import prices_csv
from pullticker.recognition.fusion import inspect
from pullticker.sessions import NAME, MissingSession
from pullticker.source_archive import archive
from pullticker.sources import PROFILES


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


class LocalServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR permits two listeners on the same address.
    allow_reuse_address = os.name != "nt"
    allow_reuse_port = False

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def parse_request(self):
        if not super().parse_request():
            return False
        hosts = self.headers.get_all("Host", [])
        port = self.server.server_port
        allowed = {f"{host}:{port}" for host in ("127.0.0.1", "localhost")}
        if port == 80:
            allowed.update(("127.0.0.1", "localhost"))
        if len(hosts) != 1 or hosts[0].lower() not in allowed:
            self.send_error(403, "Invalid local Host")
            return False
        return True

    def log_message(self, *args):
        pass

    def reply(self, value):
        self.send_response(200)
        if isinstance(value, bytes):
            payload = value
            self.send_header("Content-Encoding", "gzip")
        else:
            payload = encode(value)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parts = urlsplit(self.path)
        url = parts.path
        engine = self.server.engine
        market = engine.market
        if url == "/source.zip":
            buf = archive()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", 'attachment; filename="Pullticker.zip"')
            self.send_header("Content-Length", str(len(buf)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(buf)
            return
        if url == "/compute.json":
            return self.reply(engine.detector.matcher.compute)
        if url == "/catalog.json":
            revision = market.revision
            saved = getattr(self.server, "catalog", None)
            if not saved or saved[0] != revision:
                saved = (revision, gzip.compress(encode(engine.cards.copy()), compresslevel=2))
                self.server.catalog = saved
            return self.reply(saved[1])
        if url == "/state":
            query = parse_qs(parts.query)
            player = query.get("player", [""])[0]
            if not NAME.fullmatch(player):
                return self.send_error(400)
            try:
                state = engine.state(player)
            except MissingSession:
                if query.get("view") in (["overlay"], ["restore"]):
                    return self.reply(None)
                return self.send_error(404)
            if query.get("view") == ["overlay"]:
                state = {k: state[k] for k in ("display", "balance")}
            elif query.get("view") == ["control"]:
                state["search"] = engine.detector.matcher.mode
                if hasattr(self.server, "obs"):
                    state["bridge"] = self.server.obs.state(player)
            return self.reply(state)
        if url.startswith("/prices/"):
            card = unquote(url[8:])
            if card not in engine.cards:
                return self.send_error(404)
            sale_key = card + (
                "#reverse" if parse_qs(parts.query).get("variant") == ["reverse"] else ""
            )
            return self.reply(
                dict(
                    card=engine.cards[card],
                    population=market.pop.get(sale_key),
                    sales=market.sales.get(sale_key, {}),
                    prices=market.prices.get(sale_key, {}),
                )
            )
        feeds = {
            "/coverage.json": engine.detector.coverage,
            "/products.json": engine.products,
            "/market.json": market.status,
            "/sales.json": market.sales,
            "/ranks.json": market.ranks,
            "/sources.json": PROFILES,
        }
        if url in feeds:
            return self.reply(feeds[url])
        if url in ("/prices.csv", "/hits.csv"):
            hits = url == "/hits.csv"
            buf = prices_csv(engine.cards.copy(), market.sales, market.pop, only_hits=hits)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            name = "Hitpreise.csv" if hits else "Kartenpreise.csv"
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(buf)))
            self.end_headers()
            self.wfile.write(buf)
            return
        if url == "/sets":
            # Use the current UI even with an inventory created by an older version.
            try:
                sets = list(rows("Sets"))
                day = inventory_day()
            except FileNotFoundError:
                return self.send_error(404)
            count = sum(int(r[5]) + int(r[10]) for r in sets)
            template = (WEB / "inventory.html").read_text(encoding="utf-8")
            buf = (
                template.replace("__TOTAL__", str(len(sets)))
                .replace("__DAY__", day)
                .replace("__CARDS__", str(count))
                .replace("__ROWS__", json.dumps(sets).replace("<", r"\u003c"))
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(buf)))
            self.end_headers()
            self.wfile.write(buf)
            return
        reports = {
            "/sets.xlsx": (
                "Pullticker-Setkatalog.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            "/sets.csv": ("Sets.csv", "text/csv; charset=utf-8"),
            "/cards.csv": ("Karten.csv", "text/csv; charset=utf-8"),
        }
        if url in ("/LICENSE", "/NOTICE"):
            path, mime = ROOT / url[1:], "text/plain; charset=utf-8"
        elif url in reports:
            name, mime = reports[url]
            path = DATA / "inventory" / name
        elif url in (
            "/obs.js",
            "/i18n.js",
            "/opening.js",
            "/view.js",
            "/player.js",
            "/links.js",
            "/capture.js",
        ):
            path, mime = WEB / url[1:], "text/javascript"
        elif url == "/link-player":
            path, mime = WEB / "link-player.html", "text/html; charset=utf-8"
        elif url == "/":
            path, mime = WEB / "index.html", "text/html; charset=utf-8"
        elif url.startswith("/en/") and url.endswith(".webp"):
            path = engine.detector.images.get(unquote(url[4:-5]))
            if not path:
                return self.send_error(404)
            mime = "image/webp"
        elif url == "/overlay":
            path, mime = WEB / "overlay.html", "text/html; charset=utf-8"
        else:
            return self.send_error(404)
        if not path.is_file():
            return self.send_error(404)
        size = path.stat().st_size
        start, end = 0, size - 1
        part = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if part:
            start = int(part[1])
            end = min(end, int(part[2] or end))
            if start > end:
                return self.send_error(416)
        self.send_response(206 if part else 200)
        if url in reports and url != "/sets":
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        if part:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        try:
            with path.open("rb") as f:
                f.seek(start)
                while f.tell() <= end:
                    buf = f.read(min(262144, end - f.tell() + 1))
                    if not buf:
                        break
                    self.wfile.write(buf)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        try:
            self.post()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except MissingSession:
            self.send_error(409, "Session missing. Reload player to initialize.")
        except (KeyError, ValueError, TypeError, OverflowError) as err:
            logging.warning("Ungültige Anfrage %s: %s", self.path, err)
            self.send_error(400)
        except Exception:
            logging.exception("Fehler in %s", self.path)
            self.send_error(500)

    def post(self):
        engine = self.server.engine
        length = int(self.headers.get("Content-Length", "0"))
        limit = {
            "/inspect": 1024,
            "/obs": 8192,
            "/detect": 500000,
            "/match": 500000,
            "/frame": 10000000,
            "/session": 5000000,
        }.get(self.path)
        if not limit:
            return self.send_error(404)
        if not 0 < length < limit:
            return self.send_error(413)
        data = self.rfile.read(length)
        if self.path == "/inspect":
            tokens = data.decode("ascii", "replace").split(",")
            if len(tokens) > 12 or not all(re.fullmatch("[a-f0-9]{32}", x) for x in tokens):
                return self.send_error(400)
            result = inspect(tokens)
            if not result:
                return self.send_error(404)
            return self.reply(result)
        key = self.headers.get("X-Player", "")
        if not NAME.fullmatch(key):
            return self.send_error(400)
        if self.path == "/obs":
            if (
                self.headers.get_content_type() != "application/json"
                or self.headers.get("Origin") != "http://" + self.headers["Host"]
            ):
                return self.send_error(403)
            return self.reply(self.server.obs.action(key, json.loads(data)))
        if self.path == "/session":
            if self.headers.get_content_type() != "application/json":
                return self.send_error(400)
            return self.reply(engine.action(key, json.loads(data)))
        if self.headers.get_content_type() != "image/jpeg":
            return self.send_error(400)
        frame = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
        if frame is None:
            return self.send_error(400)
        roi = None
        if self.path == "/frame":
            roi = self.headers.get("X-Crop", "full")
            if roi.startswith("{"):
                roi = json.loads(roi)
        elif frame.shape[:2] not in ((540, 556), (720, 742)):
            return self.send_error(400)
        result = engine.process(
            frame, self.headers["X-Video-Time"], key, roi, raw=self.path == "/match"
        )
        self.reply(result)


def bind(port):
    try:
        return LocalServer(("127.0.0.1", port), Handler)
    except OSError as err:
        if err.errno not in (errno.EADDRINUSE, errno.EACCES) and getattr(
            err, "winerror", None
        ) not in (10048, 10013):
            raise
        raise SystemExit(
            f"Port {port} ist bereits belegt oder gesperrt. Läuft Pullticker schon?"
        ) from err


def serve(server, engine):
    server.engine = engine
    server.obs = ObsControl(server.server_port)
    print(f"http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()


def main():
    logging.basicConfig(level=logging.INFO)
    port = int(os.environ.get("PULLTICKER_PORT", "8767"))
    # Reserve the port before touching the database, GPU or provider quotas.
    with ExitStack() as stack:
        server = stack.enter_context(bind(port))
        aliases = [
            stack.enter_context(bind(int(alias)))
            for alias in os.getenv("PULLTICKER_ALIASES", "").split(",")
            if alias
        ]
        print("Katalog wird geladen / Loading catalogue ...", flush=True)
        engine = Engine(db_path=os.getenv("PULLTICKER_DB", DATA / "sessions/openings.sqlite3"))
        if os.getenv("PULLTICKER_REFRESH", "1") != "0":
            engine.market.start()
        for alias in aliases:
            threading.Thread(target=serve, args=(alias, engine), daemon=True).start()
        serve(server, engine)


if __name__ == "__main__":
    main()
