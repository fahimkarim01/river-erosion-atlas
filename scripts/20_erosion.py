"""Erosion statistics 2018-2025 for the Jamuna reach."""
import sys, json, warnings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from rea.config import *
from rea.pipeline import run
from rea.erosion import population_on_grid, upazila_raster, PX_HA

water, valid, tf, thr, dates, corr, tr = run()
shape = water.shape[1:]
print("threshold", round(thr, 3), "grid", shape, "corridor ha", round(corr.sum() * PX_HA))
pop = population_on_grid(shape, tf)
print("population in corridor (WorldPop 2020):", round(float(pop[corr].sum())))
ras, names = upazila_raster(shape, tf)
print("upazilas in reach:", [(n["id"], n["name"]) for n in names])

rows, per_up = [], []
yrs = YEARS
for y, t in sorted(tr.items()):
    i = yrs.index(y)
    er, ac = t["eroded"], t["accreted"]
    perm = None
    if i + 2 < len(yrs):
        perm = float((er & water[i + 2]).sum() / max(er.sum(), 1))   # still river two dry seasons later
    conf = float((er & water[i + 2]).sum() * PX_HA) if i + 2 < len(yrs) else None
    rows.append(dict(year=y, period=f"{y}-{str(y+1)[2:]}", eroded_ha=float(er.sum() * PX_HA), confirmed_ha=conf, accreted_ha=float(ac.sum() * PX_HA),
                     stable_land_ha=float(t["stable"].sum() * PX_HA), river_ha_next=float((water[i + 1] & corr).sum() * PX_HA),
                     people_on_eroded_land=float(pop[er].sum()), permanence=perm,
                     dates_y=dates[y], dates_y1=dates[yrs[i + 1]]))
    for u in names:
        m = ras == u["id"]
        per_up.append(dict(year=y, upazila=u["name"], eroded_ha=float((er & m).sum() * PX_HA), people=float(pop[er & m].sum())))
stats = pd.DataFrame(rows)
up = pd.DataFrame(per_up)
print(stats.drop(columns=["dates_y", "dates_y1"]).round(2).to_string(index=False))
tot = up.groupby("upazila")[["eroded_ha", "people"]].sum().sort_values("eroded_ha", ascending=False)
print(tot.head(8).round(0))

# sensitivity: does the ranking of years survive a different water threshold?
sens = {}
for sh in (-0.1, 0.1):
    w2, v2, _, t2, _, c2, tr2 = run(sh)
    sens[f"{sh:+.1f}"] = {y: float((tr2[y]["eroded"]).sum() * PX_HA) for y in sorted(tr2)}
sens["0.0"] = {y: float(r["eroded_ha"]) for y, r in zip(stats.year, rows)}
sdf = pd.DataFrame(sens).sort_index(); print("\nsensitivity (eroded ha) to MNDWI threshold shift:\n", sdf.round(0))
print("rank correlation across thresholds:", sdf.corr(method="spearman").round(2).to_dict())

np.savez_compressed(RESULTS / "erosion_arrays.npz", **{f"er{y}": tr[y]["eroded"] for y in tr}, **{f"ac{y}": tr[y]["accreted"] for y in tr},
                    water=water, corr=corr, transform=np.array(tf)[:6])
stats.to_csv(RESULTS / "erosion_by_year.csv", index=False); up.to_csv(RESULTS / "erosion_by_upazila.csv", index=False)
json.dump(dict(threshold=thr, sensitivity={k: {str(y): v for y, v in d.items()} for k, d in sens.items()}), open(RESULTS / "erosion_meta.json", "w"), indent=1)
