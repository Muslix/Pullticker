# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Build the visual search index. Each posting encodes the image number."""

import json

import faiss as fa
import numpy as np

from pullticker.cards.library import key, root, selection
from pullticker.cards.prepare import file

STRIDE = 512


def read(r):
    a = np.load(file(r), allow_pickle=False)
    return a[:, :4].copy().view("<u2").astype("f") / 64, a[:, 4:].astype("f") / 512


def load_index(path):
    # FAISS also opens narrow paths on Windows. Use Python file handles.
    with path.open("rb") as stream:
        return fa.read_index(fa.PyCallbackIOReader(stream.read))


def save_index(index, path):
    with path.open("wb") as stream:
        fa.write_index(index, fa.PyCallbackIOWriter(stream.write))


def build(cards):
    fa.omp_set_num_threads(8)
    training = root / "trained.faiss"
    if training.exists():
        index = load_index(training)
    else:
        rng = np.random.default_rng(42)
        subset = rng.choice(len(cards), min(5000, len(cards)), replace=False)
        # Small selections still need enough training points for 8192 cells.
        limit = max(32, 8192 * 9 // len(subset))
        sample = np.vstack([read(cards[i])[1][:limit] for i in subset])
        index = fa.index_factory(128, "PCA48,IVF8192,SQ8")
        ivf = fa.extract_index_ivf(index)
        ivf.cp.niter = 9
        ivf.cp.min_points_per_centroid = 8
        index.train(sample)
        if len(cards) >= 5000:
            save_index(index, training.with_suffix(".tmp"))
            training.with_suffix(".tmp").replace(training)
    print("trained", len(cards), flush=True)
    for start in range(0, len(cards), 256):
        block = [read(r)[1][:210] for r in cards[start : start + 256]]
        ids = np.concatenate(
            [np.arange(len(a), dtype="int64") + (i + start) * STRIDE for i, a in enumerate(block)]
        )
        index.add_with_ids(np.vstack(block), ids)
        if start % 2048 == 0:
            print(start, index.ntotal, flush=True)
    save_index(index, root / "new.faiss")
    (root / "new.json").write_text(json.dumps([key(r) for r in cards]))
    (root / "new.faiss").replace(root / "cards.faiss")
    (root / "new.json").replace(root / "cards.json")


if __name__ == "__main__":
    build([r for r in selection() if file(r).exists()])
