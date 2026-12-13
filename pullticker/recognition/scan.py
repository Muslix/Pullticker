# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""RootSIFT matching and geometric validation for the starter catalogue."""

import collections
import logging
import os
from concurrent.futures import ThreadPoolExecutor

import cv2 as cv
import numpy as np

from pullticker.images import read_image
from pullticker.paths import DATA

log = logging.getLogger(__name__)

cv.setNumThreads(1)
cv.setRNGSeed(151)


def features(img):
    kp, desc = cv.SIFT_create(nfeatures=650, contrastThreshold=0.025).detectAndCompute(img, None)
    if desc is None or not len(desc):
        return None, None
    return np.float32([k.pt for k in kp]), np.sqrt(desc / (desc.sum(1, keepdims=True) + 1e-8))


def reference(path):
    img = cv.resize(read_image(path, 0), (300, 413), interpolation=cv.INTER_AREA)
    return features(img)


class AcceleratedMatcher:
    """Search and SIFT can each fall back without disabling the other."""

    gpu = None
    gpu_extract = None

    @property
    def compute(self):
        return {
            "features": "CV-CUDA" if self.gpu_extract is not None else "CPU",
            "search": "GPU" if self.gpu is not None else "CPU",
        }

    @property
    def mode(self):
        # Keep the original /frame labels for existing clients.
        if self.gpu_extract is not None:
            return "CV-CUDA" if self.gpu is not None else "CV-CUDA/CPU"
        return self.compute["search"]

    def enable_gpu(self):
        if os.getenv("PULLTICKER_GPU") == "0":
            return
        try:
            self.gpu = self.make_gpu()
        except Exception as err:
            log.info("CPU search: %s", err)
        if os.name != "nt":
            try:
                from pullticker.recognition.gpu_features import extract

                extract(np.zeros((540, 556), np.uint8))
                self.gpu_extract = extract
            except Exception as err:
                log.info("CPU SIFT: %s", err)
        log.info("Recognition: %s", self.compute)

    def frame_features(self, frame):
        if self.gpu_extract is not None:
            try:
                return self.gpu_extract(frame)
            except Exception as err:
                self.gpu_extract = None
                log.warning("CV-CUDA disabled: %s", err)
        return features(frame)

    def disable_search(self, err):
        self.gpu = None
        log.warning("CUDA search disabled: %s", err)


class Matcher(AcceleratedMatcher):
    def __init__(self):
        self.paths = {int(f.stem): f for f in sorted((DATA / "en").glob("*.webp"))}
        if len(self.paths) != 207:
            raise RuntimeError("Bitte zuerst das Setup ausführen")
        self.paths.update({1000 + int(f.stem): f for f in sorted((DATA / "sm3/en").glob("*.webp"))})
        with ThreadPoolExecutor(8) as pool:
            refs = list(pool.map(reference, self.paths.values()))
        self.pts = np.vstack([p for p, d in refs])
        self.labels = np.repeat(list(self.paths), [len(p) for p, d in refs])
        self.descriptors = np.vstack([d for p, d in refs])
        self.index = cv.flann_Index(self.descriptors, dict(algorithm=1, trees=4))

    def make_gpu(self):
        from pullticker.recognition.gpu_search import LocalCudaSearch

        gpu = LocalCudaSearch(self.descriptors)
        sample = self.descriptors[:: max(1, len(self.descriptors) // 8)]
        _, dist = gpu.search(sample)
        if not np.allclose(dist[:, 0], 0, atol=0.0001):
            raise ValueError("CUDA nearest-neighbour mismatch")
        return gpu

    def detect(self, frame, geometry=False, checks=48, projective=False, preferred_set=None):
        pts, desc = self.frame_features(frame)
        if pts is None:
            return None
        if self.gpu is not None:
            try:
                ids, dist = self.gpu.search(desc)
            except Exception as err:
                self.disable_search(err)
        if self.gpu is None:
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
