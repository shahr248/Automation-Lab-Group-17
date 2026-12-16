@echo off
title PID tests from 45 degrees
cd /d "%~dp0"
python -m pip install --quiet --disable-pip-version-check pyserial matplotlib
python tests45.py --upload
echo.
pause
