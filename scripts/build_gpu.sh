#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
# Optional warm-up for existing installations. NVRTC targets the active GPU.
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/python -c 'from pullticker.recognition.gpu_search import probe; probe()'
