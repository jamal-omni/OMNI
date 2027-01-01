@echo off
REM Build OMNI.exe on Windows (double-click or run from project root)
python -m pip install --upgrade pyinstaller
python -m PyInstaller --onefile --name OMNI --console omni\__main__.py
echo Built dist\OMNI.exe
pause
