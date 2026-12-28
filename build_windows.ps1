# Build OMNI.exe on Windows (run in PowerShell from the project root)
# Requires Python 3.10+ on PATH. Installs PyInstaller for the build only.
$ErrorActionPreference = "Stop"
python -m pip install --upgrade pyinstaller
python -m PyInstaller --onefile --name OMNI --console omni/__main__.py
Write-Host "Built dist/OMNI.exe - sign it with your code-signing certificate before distribution."
