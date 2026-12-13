# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Offline replay of a English MEW opening. Times are seconds from video start."""

import argparse
import collections
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
import numpy as np

from sources import crop

cv.setNumThreads(1)
cv.setRNGSeed(151)


def features(img):
    kp, desc = cv.SIFT_create(nfeatures=650, contrastThreshold=0.025).detectAndCompute(img, None)
    if desc is None:
        return None, None
    return np.float32([k.pt for k in kp]), np.sqrt(desc / (desc.sum(1, keepdims=True) + 1e-8))


def reference(path):
    img = cv.resize(cv.imread(str(path), 0), (300, 413), interpolation=cv.INTER_AREA)
    return features(img)


class Matcher:
    def __init__(self):
        files = sorted(Path("en").glob("*.webp"))
        assert len(files) == 207, "Bitte zuerst sync.py ausführen"
        extra = sorted(Path("sm3/en").glob("*.webp"))
        files.extend(extra)
        with ThreadPoolExecutor(8) as pool:
            refs = list(pool.map(reference, files))
        self.pts = np.vstack([p for p, d in refs])
        self.labels = np.repeat(
            [int(f.stem) + (1000 if f.parent.parent.name == "sm3" else 0) for f in files],
            [len(p) for p, d in refs],
        )
        self.index = cv.flann_Index(np.vstack([d for p, d in refs]), dict(algorithm=1, trees=4))

    def detect(self, frame, geometry=False, checks=48, projective=False):
        pts, desc = features(frame)
        if pts is None:
            return None
        ids, dist = self.index.knnSearch(desc, 2, params=dict(checks=checks))
        good = dist[:, 0] < 0.69 * dist[:, 1]
        idx = ids[good, 0]
        labels = self.labels[idx]
        scores = []
        for card, n in collections.Counter(labels).most_common(4):
            if n < 6:
                break
            if card == 207:
                continue  # Basic energies share the same design
            match = labels == card
            unique, select = np.unique(idx[match], return_index=True)
            if len(unique) < 6:
                continue
            src = self.pts[unique]
            dst = pts[good][match][select]
            matrix, mask = cv.estimateAffinePartial2D(src, dst, ransacReprojThreshold=5)
            if matrix is None:
                continue
            valid = src[mask.ravel() == 1]
            area = cv.contourArea(cv.convexHull(valid))
            if len(valid) >= 12 and area > 2500 and 0.38 < np.linalg.norm(matrix[0, :2]) < 2.8:
                scores.append((len(valid), int(card), matrix, valid, dst[mask.ravel() == 1]))
        if not scores:
            return None
        best = max(scores, key=lambda item: item[:2])
        if not geometry:
            return best[:2]
        return refine(best, projective)


def refine(best, projective):
    count, card, matrix, src, dst = best
    if count >= 18:
        refined, _ = cv.estimateAffine2D(src, dst, ransacReprojThreshold=3)
        if refined is not None and np.linalg.norm(refined[:, :2] - matrix[:, :2]) < 0.13:
            matrix = refined
    if not projective:
        return count, card, matrix
    # Avoid extrapolating a perspective fit from a tiny visible patch.
    transform = None
    if count >= 24 and cv.contourArea(cv.convexHull(src)) > 17000:
        h, mask = cv.findHomography(src, dst, cv.RANSAC, 2.4)
        if h is not None and mask.sum() >= 20:
            corners = np.float32([[0, 0], [300, 0], [300, 413], [0, 413]])
            affine = corners @ matrix[:, :2].T + matrix[:, 2]
            mapped = cv.perspectiveTransform(corners[None], h)[0]
            if np.linalg.norm(mapped - affine, axis=1).max() < 21:
                transform = h
    return count, card, matrix, transform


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
    begin = time.monotonic()
    samples = []
    with ThreadPoolExecutor(8) as pool:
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
            Path(f"sm3/en/{num - 1000}.json" if num > 1000 else f"en/{num:03}.json").read_text()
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
