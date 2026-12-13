# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Optional CUDA shortlist for the locally built FAISS index. One index per process."""

import ctypes as ct
from functools import lru_cache
from pathlib import Path
from threading import Lock

import faiss as fa
import numpy as np

_lock = Lock()


@lru_cache(maxsize=1)
def device(index):
    lib = ct.CDLL(str(Path(__file__).with_name("libsearch.so").resolve()))
    lib.upload.argtypes = [ct.c_void_p] * 5
    lib.verify.argtypes = [ct.c_void_p, ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_int, ct.c_void_p]
    lib.verify.restype = ct.c_char_p
    lib.search.argtypes = [ct.c_int] + [ct.c_void_p] * 3
    lib.upload.restype = lib.search.restype = ct.c_char_p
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
    error = lib.upload(*(a.ctypes.data for a in (centers, params, offsets, ids, codes)))
    if error:
        raise RuntimeError(error)
    return lib


class CudaSearch:
    def __init__(self, index):
        self.index = index
        self.pca = fa.downcast_VectorTransform(index.chain.at(0))
        self.lib = device(index)

    def search(self, x, k):
        if k != 5 or not 1 <= len(x) <= 370:
            return self.index.search(x, k)
        q = np.ascontiguousarray(self.pca.apply_py(x), dtype="f")
        ids = np.empty((len(x), 25), dtype="i")
        dist = np.empty(ids.shape, dtype="f")
        with _lock:
            error = self.lib.search(len(q), q.ctypes.data, ids.ctypes.data, dist.ctypes.data)
        if error:
            raise RuntimeError(error)
        order = dist.argsort(axis=1)[:, :5]
        return tuple(np.take_along_axis(a, order, axis=1) for a in (dist, ids))

    def verify(self, desc, transposed):
        desc = np.ascontiguousarray(desc, dtype="f")
        refs = np.concatenate([a.ravel() for a in transposed])
        offsets = np.cumsum([0] + [a.shape[1] for a in transposed], dtype="i")
        result = np.empty((len(transposed), len(desc)), dtype="i")
        with _lock:
            error = self.lib.verify(
                desc.ctypes.data,
                len(desc),
                refs.ctypes.data,
                offsets.ctypes.data,
                len(transposed),
                result.ctypes.data,
            )
        if error:
            raise RuntimeError(error)
        return result
