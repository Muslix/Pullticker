#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE
export PULLTICKER_PORT="${PULLTICKER_PORT:-8767}"
exec .venv/bin/python -u -m pullticker.server
