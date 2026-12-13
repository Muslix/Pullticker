# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
export OPENBLAS_NUM_THREADS=1
export OMP_WAIT_POLICY=PASSIVE
PYTHON=.venv/bin/python

.PHONY: test check run browser
test:
	$(PYTHON) -m unittest discover
	node test-opening.cjs
check: test
	node --check player.js
	node --check opening.js
	$(PYTHON) source_archive.py --check
run:
	./start.sh
browser:
	node test-player.cjs
