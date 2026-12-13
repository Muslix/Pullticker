# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
import unittest

from pullticker.pricing.sales import select


class SalesTests(unittest.TestCase):
    def test_poketrace(self):
        row = dict(soldAt="2026-10-10", grader="PSA", grade="10", price=45, currency="USD")
        rows = [
            row,
            dict(row, price=50, soldAt="2026-10-11"),
            dict(row, anomalyFlag=True, soldAt="2026-10-12"),
        ]
        self.assertEqual(select(rows)["PSA 10"]["usd"], 50)
