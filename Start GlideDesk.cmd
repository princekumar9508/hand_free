@echo off
cd /d "%~dp0"
py -3.12 -V >nul 2>&1
if errorlevel 1 (
    python launch.py --voice
) else (
    py -3.12 launch.py --voice
)
if errorlevel 1 (
    echo Install 64-bit Python 3.12 from python.org with Add Python to PATH selected, then retry.
    pause
)
