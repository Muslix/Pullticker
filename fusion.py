# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""On-demand focus stacking of observations from one uninterrupted sighting."""

import base64
import secrets
import time
from collections import OrderedDict
from threading import Lock

import cv2 as cv
import numpy as np

# Images never leave the local machine. The browser only gets opaque handles
# until the inspection dialog is opened.
_buffer = OrderedDict()
_lock = Lock()


def retain(image, key, num, t):
    ok, encoded = cv.imencode(".jpg", image, [cv.IMWRITE_JPEG_QUALITY, 96])
    if not ok:
        return None
    token = secrets.token_hex(16)
    with _lock:
        _buffer[token] = (time.monotonic(), key, num, t, encoded)
        while len(_buffer) > 600 or time.monotonic() - next(iter(_buffer.values()))[0] > 1800:
            _buffer.popitem(last=False)
    return token


def register(base, image):
    # Recover small residual perspective errors after card matching. Reject
    # candidates whose matches cover just one corner, a finger or a specular spot.
    a, b = [cv.cvtColor(im, cv.COLOR_BGR2GRAY) for im in (base, image)]
    height, width = a.shape
    mask = np.zeros_like(a)
    mask[38:-38, 38:-38] = 255
    pts = cv.goodFeaturesToTrack(a, 240, 0.012, 10, mask=mask)
    if pts is None or len(pts) < 20:
        return None
    dst, valid, err = cv.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(19, 19), maxLevel=2)
    include = (valid.ravel() != 0) & (err.ravel() < 24)
    if include.sum() < 18:
        return None
    H, inliers = cv.findHomography(dst[include], pts[include], cv.RANSAC, 1.8)
    if H is None or inliers.sum() < 16:
        return None
    spread = cv.contourArea(cv.convexHull(pts[include][inliers.ravel() != 0]))
    if spread < 0.23 * width * height:
        return None
    corners = np.float32([[[0, 0], [width, 0], [width, height], [0, height]]])
    if np.linalg.norm(cv.perspectiveTransform(corners, H) - corners, axis=2).max() > 13:
        return None
    return cv.warpPerspective(image, H, (width, height))


def smooth(a, radius):
    return cv.boxFilter(a, cv.CV_32F, (radius, radius))


def combine(images):
    """Select whole patches, preserving the original pixels away from transitions."""
    data = np.asarray(images, dtype=np.float32)
    center = np.median(data, axis=0)
    scores = []
    for i, im in enumerate(data):
        gray = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
        detail = np.log1p(smooth(np.abs(cv.Laplacian(gray, cv.CV_32F)), 27))
        residual = np.abs(im - center).mean(axis=2)
        # Prefer persistent detail over moving occlusions and changing reflections.
        mismatch = smooth(np.maximum(residual - 12, 0), 27)
        clipped = smooth(((im.min(axis=2) > 246) | (im.max(axis=2) < 5)).astype(np.float32), 29)
        score = detail - 0.044 * mismatch - 3.5 * clipped
        if not i:
            score += 0.12
        if len(images) == 2 and i:
            score -= 0.045 * mismatch
        scores.append(smooth(score, 23))
    labels = np.argmax(scores, axis=0).astype(np.uint8)
    labels[:20] = labels[-20:] = 0
    labels[:, :20] = labels[:, -20:] = 0
    result = np.zeros_like(center)
    for i, im in enumerate(data):
        weights = smooth((labels == i).astype(np.float32), 9)
        result += im * weights[:, :, None]
    return np.clip(result, 0, 255).astype(np.uint8), labels


def encode(im):
    return base64.b64encode(cv.imencode(".jpg", im, [cv.IMWRITE_JPEG_QUALITY, 96])[1]).decode()


def inspect(tokens):
    with _lock:
        if (
            not tokens
            or tokens[0] not in _buffer
            or time.monotonic() - _buffer[tokens[0]][0] >= 1800
        ):
            return None
        samples = [
            _buffer[k]
            for k in dict.fromkeys(tokens)
            if k in _buffer and time.monotonic() - _buffer[k][0] < 1800
        ]
    if not samples:
        return None
    _, key, num, base_t, _ = samples[0]
    times = []
    imgs = []
    for _, player, n, t, encoded in samples:
        if (
            player != key
            or n != num
            or abs(t - base_t) > 12
            or any(abs(t - other) < 0.07 for other in times)
        ):
            continue
        image = cv.imdecode(encoded, 1)
        if imgs:
            image = register(imgs[0], image)
            if image is None:
                continue
        imgs.append(image)
        times.append(t)
    out = {"times": times, "images": [encode(im) for im in imgs]}
    if len(imgs) >= 3:
        merged, labels = combine(imgs)
        out["composite"] = encode(merged)
        out["sources"] = len(np.unique(labels))
        out["map"] = base64.b64encode(labels.tobytes()).decode()
    return out
