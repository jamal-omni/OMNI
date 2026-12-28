@echo off
REM OMNI launcher for Windows (no install needed beyond Python 3.10+)
cd /d %~dp0
python -m omni %*
