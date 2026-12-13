@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    where uv >nul 2>nul
    if errorlevel 1 (
        py -3.13 -m venv .venv || exit /b 1
    ) else (
        uv venv --python 3.13 .venv || exit /b 1
    )
)
".venv\Scripts\python.exe" -X utf8 -m scripts.bootstrap %*
exit /b %errorlevel%
