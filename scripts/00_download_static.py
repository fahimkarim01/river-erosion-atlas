"""Download the non-imagery inputs (WorldPop 2020 grid, upazila boundaries). Imagery: scripts/10_fetch_seasons.py"""
import urllib.request
from pathlib import Path
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"; RAW.mkdir(parents=True, exist_ok=True)
FILES = {
    "worldpop_bgd_2020.tif": "https://data.worldpop.org/GIS/Population/Global_2015_2030/R2024B/2020/BGD/v1/100m/constrained/bgd_pop_2020_CN_100m_R2024B_v1.tif",
    "bgd_adm3.geojson": "https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/BGD/ADM3/geoBoundaries-BGD-ADM3_simplified.geojson",
}
for n, u in FILES.items():
    if (RAW / n).exists():
        print("have", n); continue
    print("get ", n); urllib.request.urlretrieve(u, RAW / n)
