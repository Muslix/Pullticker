# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Open files with Python so OpenCV never has to interpret Windows paths."""

from pathlib import Path

import cv2 as cv
import numpy as np


def read_image(path, flags=cv.IMREAD_COLOR):
    data = np.frombuffer(Path(path).read_bytes(), dtype=np.uint8)
    image = cv.imdecode(data, flags) if data.size else None
    if image is None:
        raise ValueError(f"Cannot decode image: {path}")
    return image


def write_image(path, image):
    path = Path(path)
    ok, encoded = cv.imencode(path.suffix, image)
    if not ok:
        raise ValueError(f"Cannot encode image: {path}")
    path.write_bytes(encoded.tobytes())
