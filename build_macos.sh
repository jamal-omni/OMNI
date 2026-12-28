#!/usr/bin/env bash
# Build OMNI.app on macOS (run on a Mac from the project root)
set -e
python3 -m pip install --upgrade pyinstaller
python3 -m PyInstaller --onefile --windowed --name OMNI omni/__main__.py
echo "Built dist/OMNI.app - codesign/notarize with your Apple Developer ID before distribution."
