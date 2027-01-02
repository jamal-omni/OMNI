"""Windows build wrapper; install reviewed PyInstaller separately."""
import subprocess, sys
from pathlib import Path
if __name__=="__main__":
    sys.exit(subprocess.call([sys.executable,str(Path(__file__).with_name("build_release.py")),"--format","native"]))
