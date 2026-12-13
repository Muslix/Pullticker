# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Build local templates from four user-supplied close-ups of the MEW stamp."""

import argparse
from pathlib import Path

import cv2 as cv
import numpy as np

from pullticker.images import read_image
from pullticker.paths import DATA


def calibrate(files, destination):
    templates = []
    for path in files:
        img = read_image(path, cv.IMREAD_GRAYSCALE)
        if img is None or min(img.shape) < 8 or not 1.8 <= img.shape[1] / img.shape[0] <= 3.2:
            raise ValueError(f"{path} ist kein geeigneter Ausschnitt des MEW-Aufdrucks")
        tile = cv.resize(img, (32, 13), interpolation=cv.INTER_AREA)
        if tile.std() < 8:
            raise ValueError(f"{path} hat zu wenig Kontrast")
        templates.append(tile)
    if len(templates) != 4:
        raise ValueError("Vier Ausschnitte erforderlich")
    destination.parent.mkdir(exist_ok=True, parents=True)
    temp = destination.with_suffix(".tmp")
    with temp.open("wb") as file:
        np.save(file, np.stack(templates), allow_pickle=False)
    temp.replace(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "files", nargs=4, metavar="STAMP", type=Path, help="Normal, Reverse, Normal, Reverse"
    )
    args = parser.parse_args()
    calibrate(args.files, DATA / "calibration/mew.npy")
