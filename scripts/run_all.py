"""Reproduce everything. The imagery step takes ~30-60 min on a home connection (about 10 seasons x 5 dates)."""
import subprocess, sys
from pathlib import Path
here = Path(__file__).parent
steps = [["00_download_static.py"], ["10_fetch_seasons.py", *map(str, range(2017, 2027))], ["20_erosion.py"], ["21_forecast.py"], ["22_export_site.py"]]
for s in steps:
    print("\n===", " ".join(s), "===", flush=True)
    subprocess.run([sys.executable, str(here / s[0]), *s[1:]], check=True)
print("\nDone. Open site/index.html")
