"""Build and validate the firmware using the active Python environment."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
for args in [
    ["prepare.py"],
    ["-m", "platformio", "run", "-c", "p5.ini"],
    ["tools/check.py", "--env", "p5"],
]:
    subprocess.run([sys.executable, *args], cwd=root, check=True)
