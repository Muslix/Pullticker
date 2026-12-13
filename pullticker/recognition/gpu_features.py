# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""CV-CUDA SIFT, ordered by response like the OpenCV reference extractor."""

import cupy as cp
import cvcuda
import numpy as np


def extract(frame):
    image = cp.asarray(frame[None, :, :, None])
    result = cvcuda.sift(
        cvcuda.as_tensor(image, "NHWC"), max_features=4096, contrast_threshold=0.025
    )
    xy, meta, desc, count = (cp.asarray(x.cuda()) for x in result)
    cp.cuda.runtime.deviceSynchronize()
    n = min(int(count.get()[0, 0]), 4096)
    if n == 0:
        return None, None
    selected = np.argsort(-meta[0, :n].get()[:, 1], kind="stable")[:650]
    pts = xy[0, :n].get()[selected, :2]
    d = desc[0, :n].get()[selected].astype("f")
    return np.ascontiguousarray(pts), np.sqrt(d / (d.sum(1, keepdims=True) + 1e-8))
