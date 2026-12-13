@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Copyright (C) 2026 Muslix. See NOTICE for section 7 terms and NVIDIA permission.
setlocal
cd /d "%~dp0" || goto :failure
if exist "uv.exe" set "PATH=%CD%;%PATH%"
if not exist ".venv\Scripts\python.exe" (
    where uv >nul 2>nul
    if errorlevel 1 (
        where py >nul 2>nul
        if errorlevel 1 (
            echo Bitte uv installieren / Please install uv:
            echo winget install --id astral-sh.uv -e
            echo Danach ein neues Fenster oeffnen / Then open a new terminal.
            goto :failure
        )
        py -3.13 -m venv .venv || goto :failure
    ) else (
        uv venv --python 3.13 .venv || goto :failure
    )
)
".venv\Scripts\python.exe" -X utf8 -m scripts.bootstrap %*
if errorlevel 1 goto :failure
exit /b 0

:failure
if not defined CI pause
exit /b 1
