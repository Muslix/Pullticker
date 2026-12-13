# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Read one OBS source via obs-websocket 5 and forward JPEGs to Pullticker."""

import argparse
import base64
import getpass
import hashlib
import json
import os
import statistics
import sys
import time
from contextlib import contextmanager
from urllib.parse import quote

import requests
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from pullticker.sessions import NAME
from pullticker.sources import bounds


def digest(value):
    return base64.b64encode(hashlib.sha256(value.encode()).digest()).decode()


def identify(socket, password):
    hello = json.loads(socket.recv(timeout=5))
    if hello["op"] != 0:
        raise ValueError("Keine OBS-Begrüßung")
    data = {"rpcVersion": 1, "eventSubscriptions": 0}
    auth = hello["d"].get("authentication")
    if auth:
        if not password:
            raise ValueError("OBS-WebSocket-Passwort fehlt")
        secret = digest(password + auth["salt"])
        data["authentication"] = digest(secret + auth["challenge"])
    socket.send(json.dumps(dict(op=1, d=data)))
    if json.loads(socket.recv(timeout=5))["op"] != 2:
        raise ValueError("OBS-Anmeldung fehlgeschlagen")


class FrameUnavailable(ValueError):
    """The source is temporarily unable to render a screenshot."""


def request(socket, kind, **params):
    key = str(time.monotonic_ns())
    data = dict(requestType=kind, requestId=key, requestData=params)
    socket.send(json.dumps(dict(op=6, d=data)))
    message = json.loads(socket.recv(timeout=5))
    result = message["d"]
    if message["op"] != 7 or result["requestId"] != key:
        raise ValueError("Unerwartete Antwort von OBS")
    status = result["requestStatus"]
    if not status["result"]:
        message = status.get("comment") or f"OBS-Fehler {status.get('code')}"
        if kind == "GetSourceScreenshot" and (
            status.get("code") in (207, 700)
            or any(term in message.lower() for term in ("failed to render", "not ready"))
        ):
            raise FrameUnavailable(message)
        raise ValueError(message)
    return result.get("responseData", {})


def screenshot(socket, source, width):
    data = request(
        socket,
        "GetSourceScreenshot",
        sourceName=source,
        imageFormat="jpg",
        imageWidth=width,
        imageCompressionQuality=92,
    )
    image = data.get("imageData") if isinstance(data, dict) else None
    if not isinstance(image, str):
        raise FrameUnavailable("OBS liefert kein Bild")
    header, _, encoded = image.partition(",")
    if header not in ("data:image/jpg;base64", "data:image/jpeg;base64"):
        raise FrameUnavailable("OBS liefert kein JPEG")
    try:
        jpeg = base64.b64decode(encoded, validate=True)
    except ValueError as err:
        raise FrameUnavailable("Ungültiges OBS-Bild") from err
    if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
        raise FrameUnavailable("Unvollständiges OBS-Bild")
    return jpeg


def parse_crop(value):
    if value.startswith("{"):
        area = json.loads(value)
    elif "," in value:
        area = dict(zip(("x", "y", "width", "height"), map(float, value.split(",")), strict=True))
    else:
        bounds(value)
        return value
    bounds(area)
    return json.dumps(area, separators=(",", ":"))


def forward(session, url, player, crop, stamp, jpeg):
    headers = {
        "Content-Type": "image/jpeg",
        "X-Player": player,
        "X-Crop": crop,
        "X-Video-Time": str(stamp),
    }
    response = session.post(url + "/frame", data=jpeg, headers=headers, timeout=(2, 5))
    response.raise_for_status()
    return response.json()


def report(times, elapsed):
    columns = []
    for label, series in zip(("OBS", "Pullticker", "Gesamt"), zip(*times)):
        ordered = sorted(series)
        p95 = ordered[(95 * len(ordered) - 1) // 100]
        columns.append(f"{label} {statistics.median(series):.1f}/{p95:.1f} ms")
    print(
        f"{len(times)} Bilder · {len(times) / elapsed:.1f} fps · Median/P95 · "
        + " · ".join(columns),
        flush=True,
    )


def stream(socket, session, args, stop=None, status=None):
    times = []
    last = None
    start = time.monotonic()
    count = failures = 0
    while stop is None or not stop.is_set():
        t = time.monotonic()
        stamp = time.time()
        try:
            jpeg = screenshot(socket, args.source, args.width)
        except FrameUnavailable as err:
            if status:
                status("waiting")
            failures += 1
            if failures == 1 or failures % 30 == 0:
                print(f"OBS-Bild übersprungen ({err}). Neuer Versuch folgt.", file=sys.stderr)
            if args.frames and failures >= 10:
                raise
            time.sleep(min(2, 2 ** min(failures - 1, 6) / args.fps))
            continue
        failures = 0
        if stop is not None and stop.is_set():
            return
        ready = time.monotonic()
        result = forward(session, args.url, args.player, args.crop, stamp, jpeg)
        if status:
            status("running")
        done = time.monotonic()
        times.append(tuple(1000 * d for d in (ready - t, done - ready, done - t)))
        count += 1
        state = result["state"]
        if state["active"] != last:
            last = state["active"]
            if last:
                print(
                    f"{last} · {state['display']['name']} · {state['balance']['count']} gezählt",
                    flush=True,
                )
        if count == args.frames:
            report(times, done - start)
            return
        if not args.frames and done - start >= 30:
            report(times, done - start)
            times.clear()
            start = done
        # At most one frame in flight. Never catch up with queued screenshots.
        time.sleep(max(0, t + 1 / args.fps - time.monotonic()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source", help="Name der OBS-Kartenkamera oder Medienquelle")
    source.add_argument("--list", action="store_true", help="Namen der OBS-Quellen auflisten")
    parser.add_argument("--obs-host", default="127.0.0.1")
    parser.add_argument("--obs-port", type=int, default=4455)
    parser.add_argument("--player", default="obs")
    parser.add_argument("--crop", default="full", help="Profil, x,y,width,height oder JSON")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--fps", type=float, default=10)
    parser.add_argument(
        "--frames", type=int, default=0, help="Nach N Bildern mit Messwerten beenden"
    )
    args = parser.parse_args()
    args.url = "http://127.0.0.1:" + os.getenv("PULLTICKER_PORT", "8767")
    if (
        not NAME.fullmatch(args.player)
        or not 1 <= args.fps <= 30
        or not 320 <= args.width <= 3840
        or args.frames < 0
    ):
        parser.error("Sitzungsname, Bildrate, Breite oder Bildanzahl ungültig")
    try:
        args.crop = parse_crop(args.crop)
    except (ValueError, KeyError, TypeError):
        parser.error("Ungültiger Bildausschnitt")
    password = os.getenv("OBS_WEBSOCKET_PASSWORD")
    if password is None and sys.stdin.isatty():
        password = getpass.getpass("OBS-WebSocket-Passwort: ")
    if not args.list:
        print(f"Overlay {args.url}/overlay?player={quote(args.player)}", flush=True)
    run(args, password)


@contextmanager
def connection(url, password):
    with connect(
        url, proxy=None, compression=None, max_size=16_000_000, open_timeout=5, close_timeout=2
    ) as socket:
        identify(socket, password)
        yield socket


def inputs(socket):
    return [item["inputName"] for item in request(socket, "GetInputList")["inputs"]]


def run(args, password, stop=None, status=None):
    ws_url = f"ws://{args.obs_host}:{args.obs_port}"
    with requests.Session() as session:
        session.trust_env = False
        while stop is None or not stop.is_set():
            try:
                with connection(ws_url, password) as socket:
                    if args.list:
                        for name in inputs(socket):
                            print(name)
                        return
                    stream(socket, session, args, stop, status)
                    return
            except (OSError, WebSocketException) as error:
                if (
                    args.frames
                    or args.list
                    or getattr(getattr(error, "rcvd", None), "code", None) == 4009
                ):
                    raise
                print(f"Verbindung unterbrochen ({error}). Neuer Versuch in 3 s.", file=sys.stderr)
                if stop is None:
                    time.sleep(3)
                else:
                    status("reconnecting")
                    stop.wait(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, WebSocketException, ValueError, KeyError) as error:
        sys.exit(f"OBS-Brücke: {error}")
