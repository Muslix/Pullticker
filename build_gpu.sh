#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
set -eu
cuda=${CUDA_HOME:-/usr/local/cuda}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
# CUDA 12 headers predate the matching noexcept declarations in glibc 2.43.
# Adjust a private build copy only.
cp -rL "$cuda/include" "$tmp/include"
sed -Ei '/^extern .* (sinpi|cospi|rsqrt)f?\((double|float) x\);/s/;/ noexcept;/' "$tmp/include/crt/math_functions.h"
"$cuda/bin/nvcc" -I"$tmp/include" -ccbin g++-13 -O3 -shared -Xcompiler -fPIC -arch=sm_89 search.cu -o "$tmp/libsearch.so"
mv "$tmp/libsearch.so" libsearch.so
