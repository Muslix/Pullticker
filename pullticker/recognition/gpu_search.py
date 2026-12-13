# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""CUDA search for the starter catalogue and the full local FAISS index."""

from functools import lru_cache
from pathlib import Path

import cupy as cp
import faiss as fa
import numpy as np


@lru_cache
def kernels():
    return cp.RawModule(code=Path(__file__).with_name("search.cu").read_text(encoding="utf-8"))


class LocalCudaSearch:
    def __init__(self, references):
        self.nearest = kernels().get_function("nearest")
        self.references = cp.asarray(references)
        self.lengths = cp.asarray(np.einsum("ij,ij->i", references, references))
        self.tiles = (len(references) + 8191) // 8192

    def search(self, queries):
        # Limit the temporary matrix to 128 rows even with a busy camera.
        n = len(self.references)
        shape = (len(queries), self.tiles * 2)
        ids = cp.empty(shape, dtype="i")
        dist = cp.empty(shape, dtype="f")
        for start in range(0, len(queries), 128):
            dots = cp.asarray(queries[start : start + 128]) @ self.references.T
            self.nearest(
                (self.tiles, len(dots)),
                (256,),
                (dots, self.lengths, np.int32(n), ids[start:], dist[start:]),
            )
        dist = dist.get()
        order = dist.argsort(axis=1)[:, :2]
        scores = np.take_along_axis(dist, order, axis=1)
        scores += np.einsum("ij,ij->i", queries, queries)[:, None]
        return np.take_along_axis(ids.get(), order, axis=1), np.maximum(scores, 0)


def probe():
    refs = np.eye(128, dtype="f")
    ids, dist = LocalCudaSearch(refs).search(refs[:4])
    if not np.array_equal(ids[:, 0], np.arange(4)) or not np.allclose(dist, [0, 2]):
        raise RuntimeError("CUDA nearest-neighbour test failed")
    print("CUDA search ready", flush=True)


def upload(index):
    ivf = fa.downcast_index(fa.extract_index_ivf(index))
    if (ivf.nlist, ivf.code_size, ivf.d, ivf.nprobe, ivf.by_residual, ivf.sq.qtype) != (
        8192,
        48,
        48,
        5,
        True,
        0,
    ):
        raise ValueError("Unsupported index")
    centers = ivf.quantizer.reconstruct_n(0, 8192).T.copy()
    params = fa.vector_to_array(ivf.sq.trained)
    lists = ivf.invlists
    offsets = np.zeros(8193, dtype="i")
    ids = np.empty(ivf.ntotal, dtype="i")
    codes = np.empty(ivf.ntotal * 48, dtype="u1")
    start = 0
    for i in range(8192):
        n = lists.list_size(i)
        if n > 8192:
            raise ValueError("List too long")
        end = start + n
        if n:
            ids[start:end] = fa.rev_swig_ptr(lists.get_ids(i), n)
            codes[start * 48 : end * 48] = (
                fa.rev_swig_ptr(lists.get_codes(i), 48 * n).reshape(n, 48).T.ravel()
            )
        offsets[i + 1] = end
        start = end
    return tuple(cp.asarray(a) for a in (centers, params, codes, offsets, ids))


class CudaSearch:
    def __init__(self, index):
        self.index = index
        self.pca = fa.downcast_VectorTransform(index.chain.at(0))
        self.top = kernels().get_function("top")
        self.compare = kernels().get_function("compare")
        self.data = upload(index)

    def search(self, x, k):
        if k != 5 or not 1 <= len(x) <= 370:
            return self.index.search(x, k)
        q = cp.asarray(self.pca.apply_py(x), dtype="f", order="C")
        cells = cp.empty((len(x), 5), dtype="i")
        ids = cp.empty((len(x), 25), dtype="i")
        dist = cp.empty(ids.shape, dtype="f")
        args = (q, *self.data, cells, ids, dist)
        self.top((len(q),), (256,), (np.int32(1), *args))
        self.top((len(q) * 5,), (256,), (np.int32(0), *args))
        dist = dist.get()
        order = dist.argsort(axis=1)[:, :5]
        return tuple(np.take_along_axis(a, order, axis=1) for a in (dist, ids.get()))

    def verify(self, desc, transposed):
        sizes = [a.shape[1] for a in transposed]
        if not sizes or any(n < 2 or n > 512 for n in sizes):
            raise ValueError("Bad candidate size")
        refs = np.concatenate([a.ravel() for a in transposed])
        offsets = np.cumsum([0, *sizes], dtype="i")
        result = cp.empty((len(transposed), len(desc)), dtype="i")
        self.compare(
            (len(desc), len(transposed)),
            (256,),
            (cp.asarray(desc, order="C"), cp.asarray(refs), cp.asarray(offsets), result),
        )
        return result.get()
