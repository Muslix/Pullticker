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
else
    if [ ! -x .venv/bin/python ]; then python3.13 -m venv .venv; fi
fi
exec .venv/bin/python -m scripts.bootstrap "$@"
