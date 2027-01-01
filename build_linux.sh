#!/usr/bin/env bash
# Build a native OMNI binary on Linux with PyInstaller,
# or fall back to a self-contained zipapp (no installs).
set -e
cd "$(dirname "$0")"
if python3 -c "import PyInstaller" 2>/dev/null; then
  python3 -m PyInstaller --onefile --name omni omni/__main__.py
  echo "Built dist/omni"
else
  mkdir -p dist
  python3 -m zipapp . -m "omni.__main__:main" -p "/usr/bin/env python3" -o dist/OMNI-linux.pyz
  chmod +x dist/OMNI-linux.pyz
  echo "Built dist/OMNI-linux.pyz (zipapp). Run: ./dist/OMNI-linux.pyz --help"
fi
