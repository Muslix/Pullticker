#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
  ""|--test|--full) ;;
  *) echo "Usage: ./setup.sh [--test|--full]" >&2; exit 2 ;;
esac
if [ "$(uname -s)" != Linux ]; then
    echo "Pullticker requires Linux or WSL2." >&2
    exit 2
fi
if command -v uv >/dev/null 2>&1; then
    if [ ! -x .venv/bin/python ]; then uv venv --python 3.13 .venv; fi
    uv pip install --python .venv/bin/python -r requirements.txt -r inventory/requirements.txt
else
    if [ ! -x .venv/bin/python ]; then python3.13 -m venv .venv; fi
    .venv/bin/python -m pip install -r requirements.txt -r inventory/requirements.txt
fi
export OPENBLAS_NUM_THREADS=1 OMP_WAIT_POLICY=PASSIVE
if [ "${1:-}" = --test ]; then
    .venv/bin/python -m unittest discover
    node test-opening.cjs
    exit
fi
.venv/bin/python sync.py
if [ "${1:-}" = --full ]; then
    (cd inventory && ../.venv/bin/python fetch.py)
    .venv/bin/python inventory/build.py
    .venv/bin/python library.py
    .venv/bin/python details.py
    .venv/bin/python prepare.py
    .venv/bin/python build_index.py
    .venv/bin/python printcheck.py
    .venv/bin/python inventory/build.py
fi
echo "Ready. Run ./start.sh"
