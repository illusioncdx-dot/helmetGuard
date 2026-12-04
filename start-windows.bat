@echo off
setlocal
cd /d "%~dp0"
py -3.12 --version >nul 2>&1
if not errorlevel 1 (
    py -3.12 launch.py
    goto done
)
py -3.11 --version >nul 2>&1
if not errorlevel 1 (
    py -3.11 launch.py
    goto done
)
python --version >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.11 or 3.12 and enable Add Python to PATH, then run this file again.
    goto done
)
python launch.py
:done
pause
