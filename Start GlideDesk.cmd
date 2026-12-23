@echo off
setlocal
title GlideDesk - Setup and status
cd /d "%~dp0"
if not exist "launch.py" (
    echo Extract the entire ZIP first. Open Start GlideDesk.cmd inside the extracted folder.
    pause
    exit /b 1
)
py -3.12 -V >nul 2>&1
if not errorlevel 1 (
    py -3.12 -u launch.py
) else (
    python -V >nul 2>&1
    if errorlevel 1 (
        echo Install 64-bit Python 3.12 from python.org with Add Python to PATH enabled.
        pause
        exit /b 1
    )
    python -u launch.py
)
if errorlevel 1 (
    echo GlideDesk stopped. Check the error above. Keep this window open if you need help.
    pause
    exit /b 1
)
