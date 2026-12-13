# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
from collections import Counter, defaultdict
from functools import lru_cache

import cv2 as cv
import faiss as fa
import numpy as np

from pullticker.cards.build_index import STRIDE, load_index, read
from pullticker.cards.catalog import index_rows, number
from pullticker.cards.library import path, root
from pullticker.images import read_image
from pullticker.recognition.printcheck import footer_reading
from pullticker.recognition.scan import AcceleratedMatcher, refine


class GlobalMatcher(AcceleratedMatcher):
    def __init__(self):
        self.refs = index_rows()
        self.groups = defaultdict(list)
        self.paths = {}
        self.records = {}
        for i, r in enumerate(self.refs):
            self.groups[r[3]].append(i)
            self.paths[number(r)] = path(r)
            self.records[number(r)] = r
        self.index = load_index(root / "cards.faiss")
        fa.extract_index_ivf(self.index).nprobe = 5

    def make_gpu(self):
        from pullticker.recognition.gpu_search import CudaSearch

        gpu = CudaSearch(self.index)
        sample = self.reference(0)[1][:120]
        a, _ = self.index.search(sample, 5)
        b, _ = gpu.search(sample, 5)
        if not np.allclose(a, b, atol=0.0001):
            raise ValueError("CUDA distance mismatch")
        return gpu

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
        ref = read_image(self.paths[num], 0)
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

    @lru_cache(maxsize=256)
    def same_art(self, first, second):
        # Distinguish genuine reprints from unrelated cards with the same name.
        a = self.print_band(first)[60:192, 34:266]
        b = self.print_band(second)[68:184, 42:258]
        return cv.matchTemplate(a, b, cv.TM_CCOEFF_NORMED).max() >= 0.65

    def print_score(self, frame, match):
        _, num, matrix, h = refine(match, True)
        lang, _, sid, _, label = self.records[num][:5]
        transform = h if h is not None else np.vstack([matrix, [0, 0, 1]])
        reading = footer_reading(frame, transform, lang, sid, label)
        symbol, digits = reading.get("symbol", 0), reading.get("expected", 0)
        if symbol < 0.55 or digits < 0.48:
            return 0
        return (symbol + digits) / 2

    def footer_score(self, frame, match):
        # A combined crop also works on sets without an OCR template bank.
        _, num, matrix, h = refine(match, True)
        era = self.records[num][1]
        x = 223 if era == "xy" or era.startswith(("base", "gym", "neo", "lc")) else 10
        transform = h if h is not None else np.vstack([matrix, [0, 0, 1]])
        transform = transform @ np.float64([[1, 0, x - 6], [0, 1, 374], [0, 0, 1]])
        patch = cv.warpPerspective(
            frame, transform, (77, 33), flags=cv.INTER_LINEAR | cv.WARP_INVERSE_MAP
        )
        expected = self.print_band(num)[380:401, x : x + 65]
        if expected.std() < 3:
            return 0
        return float(cv.matchTemplate(self.band(patch), expected, cv.TM_CCOEFF_NORMED).max())

    def select_print(self, frame, scores, preferred_set):
        """Only break ties between plausible reprints after checking the print."""
        top = scores[0]
        lang, _, _, cid, _, name = self.records[top[1]][:6]
        candidates = [top]
        close = set()
        for other in scores[1:]:
            if other[0] < top[0] * 0.70:
                break
            row = self.records[other[1]]
            if row[3] == cid:
                continue
            if top[0] - other[0] < max(3, top[0] * 0.075):
                close.add(row[3])
            if row[0] == lang and row[5] == name and self.same_art(top[1], other[1]):
                candidates.append(other)
        if close - {self.records[s[1]][3] for s in candidates}:
            return None
        if len(candidates) == 1:
            return top
        for evaluate, threshold in ((self.print_score, 0.63), (self.footer_score, 0.70)):
            evidence = sorted(
                ((evaluate(frame, s), i) for i, s in enumerate(candidates)), reverse=True
            )
            strength, index = evidence[0]
            if strength >= threshold and strength - evidence[1][0] >= 0.045:
                return candidates[index]
        if not close:
            return top
        selected = [
            s
            for s in candidates
            if top[0] - s[0] < max(3, top[0] * 0.075)
            and self.records[s[1]][2] + "-" + lang.lower() == preferred_set
        ]
        if len(selected) == 1:
            return selected[0]
        return None

    def detect(self, frame, geometry=True, checks=None, projective=True, preferred_set=None):
        pts, d = self.frame_features(frame)
        if pts is None:
            return
        fa.omp_set_num_threads(3)
        if self.gpu is not None:
            try:
                dist, idx = self.gpu.search(d[:370], 5)
            except Exception as err:
                self.disable_search(err)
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
            except Exception as err:
                self.disable_search(err)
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
        best = self.select_print(frame, scores, preferred_set)
        if best is None:
            return
        cid = self.records[best[1]][3]
        same = [s for s in scores if self.records[s[1]][3] == cid]
        if len(same) == 2 and same[1][0] >= 0.60 * best[0]:
            best = self.language(frame, same)
            if best is None:
                return
        if best[1] == 207 or best[1] == "de-sv03.5-207":
            return
        return refine(best, projective) if geometry else best[:2]
