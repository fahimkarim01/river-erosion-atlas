"""Download one dry season at a time and store a cloud-masked median MNDWI composite.

usage: python scripts/10_fetch_seasons.py 2017 2018 ...   (resumable: skips finished years)
"""
import sys, time, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
import numpy as np, odc.stac
from pystac_client import Client
from rea.config import *

odc.stac.configure_rio(cloud_defaults=True, aws={"aws_unsigned": True})
RAW.mkdir(parents=True, exist_ok=True)
cat = Client.open(STAC_URL)

def pick_dates(items):
    by = {}
    for it in items:
        by.setdefault(it.datetime.date(), []).append(it)
    # prefer days where both tiles are present (full coverage), then lowest cloud
    ranked = sorted(by.items(), key=lambda kv: (-len(kv[1]), np.mean([i.properties["eo:cloud_cover"] for i in kv[1]])))
    chosen = [d for d, _ in ranked[:N_DATES]]
    return sorted(chosen), by

for yr in map(int, sys.argv[1:]):
    out = RAW / f"mndwi_{yr}.npz"
    if out.exists():
        print(yr, "done already", flush=True); continue
    t0 = time.time()
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=BBOX, datetime=f"{yr}-{SEASON[0]}/{yr}-{SEASON[1]}",
                            query={"eo:cloud_cover": {"lt": CLOUD_MAX}}).items())
    days, by = pick_dates(items)
    sel = [i for d in days for i in by[d]]
    print(yr, "items", len(items), "dates", [d.isoformat() for d in days], flush=True)
    ds = odc.stac.load(sel, bands=["green", "swir16", "scl"], bbox=BBOX, crs=CRS, resolution=RES,
                       groupby="solar_day", chunks={}).compute()
    g = ds.green.astype("float32") * 1e-4
    s = ds.swir16.astype("float32") * 1e-4
    bad = ds.scl.isin(SCL_BAD) | (ds.green == 0)
    mndwi = ((g - s) / (g + s + 1e-6)).where(~bad)
    comp = mndwi.median("time", skipna=True).values.astype("float16")
    nvalid = (~bad).sum("time").values.astype("uint8")
    tf = ds.odc.geobox.affine
    np.savez_compressed(out, mndwi=comp, nvalid=nvalid, transform=np.array(tf)[:6], dates=np.array([d.isoformat() for d in days]),
                        shape=np.array(comp.shape))
    print(yr, "saved", comp.shape, f"{time.time()-t0:.0f}s", "valid>=1:", round(float((nvalid > 0).mean()), 3), flush=True)
