# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Run offline recognition on a local video."""

import argparse
import collections
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv

from pullticker.paths import DATA
from pullticker.recognition.scan import Matcher
from pullticker.sources import crop


def frames(cap, start, end, hz):
    fps = cap.get(cv.CAP_PROP_FPS)
    step = max(1, round(fps / hz))
    pos = round(start * fps)
    cap.set(cv.CAP_PROP_POS_FRAMES, pos)
    while pos < end * fps:
        ok, img = cap.read()
        if not ok:
            break
        part = crop(img, "opening")
        yield (
            round(pos / fps, 3),
            cv.resize(
                cv.cvtColor(part, cv.COLOR_BGR2GRAY), (556, 540), interpolation=cv.INTER_AREA
            ),
        )
        for _ in range(step - 1):
            cap.grab()
        pos += step


def events(samples):
    output = []
    previous = None
    for t, result in samples:
        if result is None:
            continue
        score, num = result
        if output and output[-1]["id"] == num and t - output[-1]["last"] < 1.1:
            output[-1].update(last=t, points=max(score, output[-1]["points"]))
        elif score >= 30 or (previous and previous[1] == num and t - previous[0] < 0.3):
            output.append(dict(t=t, id=num, last=t, points=score))
        previous = (t, num)
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", nargs="?", default="opening.mp4")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--end", type=float, default=float("inf"))
    parser.add_argument("--hz", type=float, default=10)
    parser.add_argument("--out", default="events.json")
    args = parser.parse_args()
    cap = cv.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit("Video fehlt")
    matcher = Matcher()
    matcher.enable_gpu()
    begin = time.monotonic()
    samples = []
    with ThreadPoolExecutor(8 if matcher.mode == "CPU" else 1) as pool:
        pending = collections.deque()
        for t, img in frames(cap, args.start, args.end, args.hz):
            pending.append((t, pool.submit(matcher.detect, img)))
            if len(pending) >= 24:
                ts, f = pending.popleft()
                samples.append((ts, f.result()))
        samples.extend((ts, f.result()) for ts, f in pending)
    out = events(samples)
    for e in out:
        num = e["id"]
        card = json.loads(
            (
                DATA / (f"sm3/en/{num - 1000}.json" if num > 1000 else f"en/{num:03}.json")
            ).read_text()
        )
        cm = card.get("pricing", {}).get("cardmarket", {})
        e.update(
            name=card["name"],
            rarity=card["rarity"],
            price=cm.get("trend"),
            avg=cm.get("avg30"),
            date=cm.get("updated", "")[:10],
        )
        print(e["t"], e["last"], e["id"], e["name"], e["points"], e["price"])
    print(len(samples), "Frames", len(out), "Ereignisse", round(time.monotonic() - begin, 2), "s")
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
