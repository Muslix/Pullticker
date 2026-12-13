@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
setlocal
cd /d "%~dp0" || exit /b 1
set OPENBLAS_NUM_THREADS=1
set OMP_WAIT_POLICY=PASSIVE
if not exist ".venv\Scripts\python.exe" (
    echo Run setup.cmd first.
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -u -m pullticker.server
exit /b %errorlevel%
