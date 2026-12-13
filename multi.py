# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
from collections import Counter, defaultdict
from functools import lru_cache

import cv2 as cv
import faiss as fa
import numpy as np

from build_index import STRIDE, read
from catalog import index_rows, number
from library import path, root
from scan import features, refine


class GlobalMatcher:
    def __init__(self):
        self.refs = index_rows()
        self.groups = defaultdict(list)
        self.paths = {}
        self.card_ids = {}
        for i, r in enumerate(self.refs):
            self.groups[r[3]].append(i)
            self.paths[number(r)] = path(r)
            self.card_ids[number(r)] = r[3]
        self.index = fa.read_index(str(root / "cards.faiss"))
        fa.extract_index_ivf(self.index).nprobe = 5
        self.gpu = None
        self.extract = features

    def enable_gpu(self):
        try:
            from gpu_search import CudaSearch

            gpu = CudaSearch(self.index)
            sample = self.reference(0)[1][:120]
            a, _ = self.index.search(sample, 5)
            b, _ = gpu.search(sample, 5)
            if not np.allclose(a, b, atol=0.0001):
                raise ValueError("CUDA distance mismatch")
            self.gpu = gpu
            print("CUDA search enabled", flush=True)
            try:
                from gpu_features import extract

                extract(np.zeros((540, 556), np.uint8))
                self.extract = extract
                print("CV-CUDA SIFT enabled", flush=True)
            except Exception as err:
                print("CPU SIFT:", err, flush=True)
        except (ImportError, OSError, RuntimeError, ValueError, AttributeError) as err:
            print("CPU search:", err, flush=True)

    @lru_cache(maxsize=256)
    def reference(self, i):
        return read(self.refs[i])

    @staticmethod
    def band(image):
        return cv.GaussianBlur(image, (3, 3), 0.65).astype("f") - cv.GaussianBlur(
            image, (9, 9), 2.3
        ).astype("f")

    @lru_cache(maxsize=96)
    def print_band(self, num):
        ref = cv.imread(str(self.paths[num]), 0)
        return self.band(cv.resize(ref, (300, 413), interpolation=cv.INTER_AREA))

    def language(self, frame, pair):
        # Repeated artwork can dominate feature votes. Compare high-frequency
        # detail in the name and rules, allowing small registration errors.
        scores = []
        for match in pair:
            _, num, matrix, homography = refine(match, True)
            flags = cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
            aligned = (
                cv.warpPerspective(frame, homography, (300, 413), flags=flags)
                if homography is not None
                else cv.warpAffine(frame, matrix, (300, 413), flags=flags)
            )
            a = self.band(aligned)
            ref = self.print_band(num)
            score = 0
            for x, y, w, h in [(52, 14, 132, 34), (24, 210, 252, 116)]:
                region = ref[y : y + h, x : x + w]
                if cv.meanStdDev(region)[1].item() < 3:
                    continue
                score += float(
                    cv.matchTemplate(
                        a[y - 7 : y + h + 7, x - 7 : x + w + 7], region, cv.TM_CCOEFF_NORMED
                    ).max()
                )
            scores.append(score)
        if max(scores) > 0.44 and abs(scores[0] - scores[1]) > 0.13:
            return pair[int(scores[1] > scores[0])]
        if pair[0][0] - pair[1][0] >= max(5, pair[0][0] * 0.15):
            return pair[0]
        return None

    @lru_cache(maxsize=128)
    def transposed(self, i):
        return self.reference(i)[1].T.copy()

    def detect(self, frame, geometry=True, checks=None, projective=True):
        try:
            pts, d = self.extract(frame)
        except Exception as err:
            if self.extract is features:
                raise
            print("CV-CUDA disabled:", err, flush=True)
            self.extract = features
            pts, d = features(frame)
        if pts is None:
            return
        fa.omp_set_num_threads(3)
        if self.gpu is not None:
            try:
                dist, idx = self.gpu.search(d[:370], 5)
            except RuntimeError as err:
                self.gpu = None
                print("CUDA disabled:", err, flush=True)
        if self.gpu is None:
            dist, idx = self.index.search(d[:370], 5)
        ids = idx // STRIDE
        # A query feature casts at most one vote per reference.
        keep = (idx >= 0) & (dist < 0.24) & (dist <= dist[:, :1] * 1.4)
        q, cols = np.nonzero(keep)
        votes = Counter(i for j, i in set(zip(q, ids[q, cols])))
        candidates = set()
        for i, n in votes.most_common(5):
            if n < 4:
                break
            candidates.update(self.groups[self.refs[i][3]])
        scores = []
        candidates = sorted(candidates)
        checked = None
        if self.gpu and candidates and len(d) <= 650:
            try:
                checked = self.gpu.verify(d, [self.transposed(i) for i in candidates])
            except RuntimeError as err:
                self.gpu = None
                print("GPU verification disabled:", err, flush=True)
        for pos, i in enumerate(candidates):
            ref, desc = self.reference(i)
            if len(desc) < 2:
                continue
            if checked is None:
                matches = [
                    m
                    for m, n in cv.BFMatcher().knnMatch(d, desc, k=2)
                    if m.distance < 0.82 * n.distance
                ]
                unique = {
                    m.trainIdx: m.queryIdx for m in sorted(matches, key=lambda m: -m.distance)
                }
            else:
                winners = checked[pos]
                query = np.flatnonzero(winners >= 0)
                if len(query) < 12:
                    continue
                delta = d[query] - desc[winners[query]]
                ordered = query[np.argsort(np.einsum("ij,ij->i", delta, delta))[::-1]]
                unique = dict(zip(winners[ordered], ordered))
            if len(unique) < 12:
                continue
            src = ref[list(unique)]
            dst = pts[list(unique.values())]
            matrix, mask = cv.estimateAffinePartial2D(
                src, dst, ransacReprojThreshold=5, maxIters=300
            )
            if matrix is None or not 0.38 < np.linalg.norm(matrix[0, :2]) < 2.8:
                continue
            ok = mask.ravel() == 1
            if ok.sum() < 12 or cv.contourArea(cv.convexHull(src[ok])) < 2500:
                continue
            scores.append((int(ok.sum()), number(self.refs[i]), matrix, src[ok], dst[ok]))
        if not scores:
            return
        scores.sort(key=lambda s: -s[0])
        best = scores[0]
        same = [s for s in scores if self.card_ids[s[1]] == self.card_ids[best[1]]]
        if any(
            self.card_ids[s[1]] != self.card_ids[best[1]]
            and best[0] - s[0] < max(3, best[0] * 0.075)
            for s in scores
        ):
            return
        if len(same) == 2 and same[1][0] >= 0.60 * best[0]:
            best = self.language(frame, same)
            if best is None:
                return
        if best[1] == 207 or best[1] == "de-sv03.5-207":
            return
        return refine(best, projective) if geometry else best[:2]
