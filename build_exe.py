"""Build dist/OMNI.exe on Windows with PyInstaller.

Run with the Python that should bundle OMNI, e.g.:
    .venv\\Scripts\\python.exe build_exe.py
Installs PyInstaller into that Python if it is missing.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        print("PyInstaller not found; installing it into", sys.executable, flush=True)
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--upgrade", "pyinstaller"]
        )
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile", "--console", "--name", "OMNI",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT),
        str(ROOT / "omni_main.py"),
    ]
    print("Running:", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=ROOT)
    exe = ROOT / "dist" / "OMNI.exe"
    print("BUILT:", exe, exe.stat().st_size if exe.exists() else "MISSING", flush=True)
    if exe.exists():
        out = subprocess.run(
            [str(exe), "--version"], capture_output=True, text=True, timeout=120
        )
        print("VERSION-OUT:", out.stdout.strip(), out.stderr.strip(), flush=True)
        out = subprocess.run(
            [str(exe), "time"], capture_output=True, text=True, timeout=120
        )
        print("TIME-OUT:", out.stdout.strip(), out.stderr.strip(), flush=True)
    return 0 if exe.exists() else 1


if __name__ == "__main__":
    sys.exit(main())
