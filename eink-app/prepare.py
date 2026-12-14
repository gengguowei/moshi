"""Generate only missing demo banks; never replace local content."""
from pathlib import Path
import datetime as dt
import subprocess
import sys

root = Path(__file__).resolve().parent
(root / "dist").mkdir(exist_ok=True)
for bank, count, pattern in [
    ("words", 1000, "word{0} · 示例单词"),
    ("idioms", 500, "成语{0} · 示例释义"),
    ("history", 366, "历史示例 {0}"),
    ("facts", 500, "知识示例 {0}"),
]:
    path = root / "assets" / "p2" / (bank + ".txt")
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            for i in range(count):
                stamp = (dt.date(2024, 1, 1) + dt.timedelta(days=i)).strftime("%m%d ") if bank == "history" else ""
                print(stamp + pattern.format(i + 1), file=f)
for script in ["art", "clock_art", "p0_font", "pack_p2"]:
    subprocess.run([sys.executable, root / "tools" / (script + ".py")], check=True)
