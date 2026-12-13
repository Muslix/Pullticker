# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Short-lived sparse optical flow. Keep every correspondence tied to a full match."""

from collections import OrderedDict
from dataclasses import dataclass

import cv2 as cv
import numpy as np

CORNERS = np.float32([[0, 0], [300, 0], [300, 413], [0, 413]])


def project(matrix, h):
    return h if h is not None else np.vstack([matrix, [0, 0, 1]])


def corners(matrix, h):
    return cv.perspectiveTransform(CORNERS[None], project(matrix, h))[0]


@dataclass
class Anchor:
    timestamp: float
    gray: np.ndarray
    result: tuple
    pixels: np.ndarray
    source: np.ndarray


def anchor(t, gray, result):
    count, num, matrix, h = result
    if count < 30:
        return
    pose = project(matrix, h)
    inner = np.float32([[16, 18], [284, 18], [284, 395], [16, 395]])
    outline = cv.perspectiveTransform(inner[None], pose)[0]
    mask = np.zeros_like(gray)
    cv.fillConvexPoly(mask, np.rint(outline).astype("i"), 255)
    pts = cv.goodFeaturesToTrack(gray, 110, 0.012, 10, mask=mask, blockSize=5)
    if pts is None or len(pts) < 40 or abs(np.linalg.det(pose)) < 1e-6:
        return
    return Anchor(
        t, gray, result, pts, cv.perspectiveTransform(pts, np.linalg.inv(pose)).reshape(-1, 2)
    )


def follow(seed, gray):
    # A new scene, occlusion or separated foreground must trigger fresh retrieval.
    options = dict(
        winSize=(17, 17),
        maxLevel=2,
        criteria=(cv.TERM_CRITERIA_COUNT | cv.TERM_CRITERIA_EPS, 12, 0.04),
    )
    pts, status, err = cv.calcOpticalFlowPyrLK(seed.gray, gray, seed.pixels, None, **options)
    valid = (status.ravel() > 0) & (err.ravel() < 19)
    if valid.sum() < 0.53 * len(valid):
        return
    prev, ok, _ = cv.calcOpticalFlowPyrLK(gray, seed.gray, pts[valid], None, **options)
    agree = (ok.ravel() > 0) & (np.linalg.norm(prev - seed.pixels[valid], axis=2).ravel() < 1.25)
    src = seed.source[valid][agree]
    dst = pts[valid][agree].reshape(-1, 2)
    if len(src) < 32:
        return
    H, inliers = cv.findHomography(src, dst, cv.RANSAC, 2.1, maxIters=100)
    if H is None:
        return
    good = inliers.ravel() > 0
    count = int(good.sum())
    src, dst = src[good], dst[good]
    if count < max(30, 0.48 * len(valid)) or cv.contourArea(cv.convexHull(src)) < 27000:
        return
    # Require support in both the artwork and the rules, not just common borders.
    if min((src[:, 1] < 185).sum(), (src[:, 1] > 220).sum()) < 7:
        return
    _, num, old, h = seed.result
    quad = corners(old, H)
    base = corners(old, h)
    ratio = cv.contourArea(quad) / max(cv.contourArea(base), 1)
    if not cv.isContourConvex(quad) or not 0.78 < ratio < 1.28:
        return
    delta = quad - base
    if np.linalg.norm(delta, axis=1).max() > 48 or np.ptp(delta, axis=0).max() > 35:
        return
    M, _ = cv.estimateAffine2D(src, dst, ransacReprojThreshold=3, maxIters=80)
    if M is None or np.linalg.norm(corners(M, None) - quad, axis=1).max() > 22:
        return
    return count, num, M, H


class Tracker:
    def __init__(self):
        self.state = OrderedDict()

    def detect(self, matcher, key, t, gray, confirmed=None, preferred_set=None):
        old = self.state.pop(key, None) if key else None
        if old and not 0 < t - old[0] <= 0.32:
            old = None
        if (
            old
            and old[2]
            and (confirmed is None or old[1] == confirmed)
            and t - old[2].timestamp <= 0.52
        ):
            result = follow(old[2], gray)
            if result:
                self.state[key] = (t, result[1], old[2])
                return result, True
        result = matcher.detect(
            gray, geometry=True, checks=24, projective=True, preferred_set=preferred_set
        )
        if result and key:
            seed = anchor(t, gray, result) if old and old[1] == result[1] else None
            self.state[key] = (t, result[1], seed)
            if len(self.state) > 12:
                self.state.popitem(last=False)
        return result, False


def outline(q, matrix, h):
    """Update projected corners only where both physical cut and keyline were measured."""
    guides = q.get("guides", {})
    bounds = [
        guides[side][0] - 16 if side in guides else 0 for side in ("left", "right", "top", "bottom")
    ]
    left, right, top, bottom = bounds
    rect = np.float32(
        [[left, top], [300 - right, top], [300 - right, 413 - bottom], [left, 413 - bottom]]
    )
    mapped = cv.perspectiveTransform(rect[None], project(matrix, h))[0]
    q["quad"] = mapped.round(1).astype("d").round(1).tolist()
    q["allEdges"] = len(guides) == 4
