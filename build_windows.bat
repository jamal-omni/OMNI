@echo off
cd /d "%~dp0"
python build_release.py --format native
exit /b %errorlevel%
