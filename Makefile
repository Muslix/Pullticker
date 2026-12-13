# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
export OPENBLAS_NUM_THREADS=1
export OMP_WAIT_POLICY=PASSIVE
PYTHON=.venv/bin/python

.PHONY: test check run browser
test:
	$(PYTHON) -m unittest discover
	node tests/test-opening.cjs
check: test
	node --check web/player.js
	node --check web/opening.js
	$(PYTHON) -m pullticker.source_archive --check
run:
	./start.sh
browser:
	node tests/test-player.cjs
