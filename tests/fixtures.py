# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
"""Small synthetic fixtures. Tests never need network, downloads or real scans."""

import cv2 as cv
import numpy as np

from pullticker.cards.catalog import make_card


def catalog_fixture():
    cards = {}
    for number in [1, 2, 6, 9, 24, 38, 40, 65, 76, 112, 115, 124, 145, 151, 166, 199, 1025]:
        sid = "sm3" if number > 1000 else "sv03.5"
        local = number % 1000
        name = "Example"
        if number == 6:
            name = "Charizard ex"
        elif number == 1025:
            name = "Example GX"
        elif 6 < local <= 165:
            name += " ex"
        row = ["EN", "sv" if sid != "sm3" else "sm", sid, "demo", str(local).zfill(3), name]
        cm = dict(idProduct=number, trend=1.25, updated="2025-01-02", **{"trend-holo": 2.5})
        data = dict(
            pricing=dict(cardmarket=cm),
            variants=dict(normal=True, reverse=True),
            thirdParty=dict(tcgplayer="502558" if local == 6 else number),
        )
        info = dict(name="151" if sid != "sm3" else "Example", cardCount=dict(official=165))
        card = make_card(row, data, info, "Glurak-ex" if number == 6 else name)
        cards[card["id"]] = card
    return cards, {}


def texture(seed):
    rng = np.random.default_rng(seed)
    img = np.full((413, 300), 180, np.uint8)
    for x, y, r, v in rng.integers([12, 12, 2, 20], [288, 401, 12, 245], size=(350, 4)):
        cv.circle(img, (int(x), int(y)), int(r), int(v), -1)
    return img
