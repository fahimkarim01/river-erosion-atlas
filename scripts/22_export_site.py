"""Render map overlays and write site/data/data.js."""
import sys, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from PIL import Image
from shapely.geometry import box, mapping
from shapely.ops import transform as shp_transform
import geopandas as gpd
from rea.config import *
from rea.pipeline import run
from rea.erosion import population_on_grid, upazila_raster, PX_HA
from rea.forecast import CELL, block_mean

water, valid, tf, thr, dates, corr, tr = run()
Y, H, W = water.shape
pop = population_on_grid((H, W), tf)
ras, names = upazila_raster((H, W), tf)
up_name = {u["id"]: u["name"] for u in names}
yrs = YEARS

# ---------------------------------------------------------------- overlays (half resolution, 2x2 max-pool so thin features survive)
def pool(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    return a[:h, :w].reshape(h // 2, 2, w // 2, 2).max(axis=(1, 3))
def png(layers, path):
    h, w = pool(layers[0][0]).shape
    img = np.zeros((h, w, 4), dtype=np.uint8)
    for mask, rgba in layers:           # later layers drawn on top
        img[pool(mask)] = rgba
    Image.fromarray(img, "RGBA").save(path, optimize=True)
RIVER, ERODE, ACCRETE = (140, 168, 196, 255), (200, 40, 28, 255), (88, 160, 104, 210)
for y, t in tr.items():
    i = yrs.index(y)
    png([(water[i + 1] & corr, RIVER), (t["accreted"], ACCRETE), (t["eroded"], ERODE)], ROOT / "docs" / "img" / f"change_{y}.png")
png([(water[-1] & corr, RIVER)], ROOT / "docs" / "img" / "river_2026.png")
sizes = {p.name: p.stat().st_size // 1024 for p in (ROOT / "docs" / "img").glob("*.png")}; print("png KB", sizes)

# ---------------------------------------------------------------- upazila outlines in pixel coordinates (full-res px; page scales by 1/2)
g = gpd.read_file(RAW / "bgd_adm3.geojson").to_crs(CRS)
inv = ~tf
clip = box(*(tf * (0, H)), *(tf * (W, 0)))
outl = []
for _, r in g.iterrows():
    geom = r.geometry.intersection(clip)
    if geom.is_empty or r.get("shapeName") not in up_name.values():
        continue
    geom = shp_transform(lambda x, y, z=None: (np.array([inv * (a, b) for a, b in zip(np.atleast_1d(x), np.atleast_1d(y))])[:, 0],
                                              np.array([inv * (a, b) for a, b in zip(np.atleast_1d(x), np.atleast_1d(y))])[:, 1]), geom).simplify(1.5)
    polys = [geom] if geom.geom_type == "Polygon" else [p for p in getattr(geom, "geoms", []) if p.geom_type == "Polygon"]
    c = geom.representative_point()
    outl.append(dict(name=r["shapeName"], polys=[[[round(x / 2, 1), round(y / 2, 1)] for x, y in p.exterior.coords] for p in polys], label=[round(c.x / 2, 1), round(c.y / 2, 1)]))

# ---------------------------------------------------------------- stats
by_year = pd.read_csv(RESULTS / "erosion_by_year.csv")
rows = []
for _, r in by_year.iterrows():
    yy = int(r.year); ii = yrs.index(yy)
    ppl_conf = float(pop[tr[yy]["eroded"] & water[ii + 2]].sum()) if ii + 2 < len(yrs) and yy >= 2021 else None
    rows.append(dict(people_confirmed=None if ppl_conf is None else round(ppl_conf), year=int(r.year), period=r.period, provisional_ha=round(r.eroded_ha), confirmed_ha=None if pd.isna(r.confirmed_ha) else round(r.confirmed_ha),
                     accreted_ha=round(r.accreted_ha), river_ha=round(r.river_ha_next), people=round(r.people_on_eroded_land) if r.year >= 2021 else None,
                     permanence=None if pd.isna(r.permanence) else round(r.permanence, 2)))
up_rows = []
for u in names:
    m = ras == u["id"]
    prov = sum(float((tr[y]["eroded"] & m).sum() * PX_HA) for y in tr)
    conf = sum(float((tr[y]["eroded"] & m & water[yrs.index(y) + 2]).sum() * PX_HA) for y in tr if yrs.index(y) + 2 < len(yrs))
    ppl = sum(float(pop[tr[y]["eroded"] & m].sum()) for y in tr if y >= 2021)
    up_rows.append(dict(name=u["name"], provisional_ha=round(prov), confirmed_ha=round(conf), people_2021_25=round(ppl)))
up_rows.sort(key=lambda r: -r["confirmed_ha"])

# ---------------------------------------------------------------- forecast layer
now = pd.read_pickle(RESULTS / "forecast_now.pkl").reset_index(drop=True)
cell_pop = np.add.reduceat(np.add.reduceat(pop[: H // CELL * CELL, : W // CELL * CELL], np.arange(0, H // CELL * CELL, CELL), axis=0), np.arange(0, W // CELL * CELL, CELL), axis=1)
now["pop"] = cell_pop[now.row, now.col]
cy, cx = now.row * CELL + CELL // 2, now.col * CELL + CELL // 2
now["upazila"] = [up_name.get(int(ras[a, b]), "") for a, b in zip(cy, cx)]
q = now.risk.quantile(0.90); now["top"] = now.risk >= q
lon_lat = [tf * (int(b), int(a)) for a, b in zip(cy, cx)]
import pyproj
tr_ll = pyproj.Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
now["lon"], now["lat"] = zip(*[tr_ll.transform(x, y) for x, y in lon_lat])
hot = (now[now.top].groupby("upazila").agg(cells=("risk", "size"), people=("pop", "sum"), mean_risk=("risk", "mean"))
       .reset_index().sort_values("people", ascending=False))
hot = [dict(upazila=r.upazila or "(river corridor)", cells=int(r.cells), people=int(round(r.people)), mean_risk=round(float(r.mean_risk), 2)) for r in hot.itertuples() if r.people >= 1]
cells = [[int(r.row), int(r.col), round(float(r.risk), 3), int(round(r.pop))] for r in now.itertuples()]
top_pts = now[now.top].sort_values("risk", ascending=False).head(12)
top_list = [dict(upazila=r.upazila or "(river corridor)", lat=round(r.lat, 3), lon=round(r.lon, 3), risk=round(float(r.risk), 2), people=int(round(r["pop"]))) for _, r in top_pts.iterrows()]

fc = json.load(open(RESULTS / "forecast.json")); meta = json.load(open(RESULTS / "erosion_meta.json"))
bt = pd.read_csv(RESULTS / "forecast_backtest.csv")
lab_base = float(bt.groupby("test_year").base_rate.first().mean())
out = dict(
    meta=dict(bbox=BBOX, crs=CRS, px_m=RES, img_scale=2, width=W // 2, height=H // 2, threshold=round(meta["threshold"], 3),
              years=[int(y) for y in tr], season_dates={str(y): dates[y] for y in yrs}, base_rate=round(lab_base, 3), cell_px=CELL // 2,
              high_risk_cut=round(float(q), 3), built=pd.Timestamp.today().strftime("%Y-%m-%d"), corridor_ha=int(corr.sum() * PX_HA),
              pop_in_corridor=int(pop[corr].sum())),
    years=rows, upazilas=up_rows, outline=outl, cells=cells, hot=hot, top=top_list,
    people_high_risk=int(now[now.top]["pop"].sum()), cells_high_risk=int(now.top.sum()),
    forecast=dict(summary=fc["summary"], per_year=fc["per_year"], importance=fc["importance"], bootstrap=fc["bootstrap"]),
    sensitivity=meta["sensitivity"],
)
txt = json.dumps(out, separators=(",", ":"))
(ROOT / "docs" / "data" / "data.js").write_text("window.REA=" + txt + ";", encoding="utf8")
print("data.js KB", len(txt) // 1024, "| high-risk cells", out["cells_high_risk"], "people in them", out["people_high_risk"], "| top hot:", hot[:4])
