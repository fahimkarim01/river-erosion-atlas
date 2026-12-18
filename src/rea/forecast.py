"""Where will the bank erode in the next monsoon? 500 m cells, features from the past only.

Row = (cell, feature-year y). Features use dry seasons <= y and erosion observed in earlier transitions.
Target = erosion in transition y -> y+1 (the monsoon after dry season y).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import ndimage as ndi

CELL = 25          # pixels per cell side (25 x 20 m = 500 m)
CELL_PX = CELL * CELL
FEATS = ["dmin", "water2km", "dwater1km", "e1", "e2", "ecum", "acc1km", "stable_frac"]


def _blocks(a: np.ndarray) -> np.ndarray:
    h, w = a.shape
    H, W = h // CELL * CELL, w // CELL * CELL
    return a[:H, :W].reshape(H // CELL, CELL, W // CELL, CELL)


def block_mean(a):
    return _blocks(a.astype("float32")).mean(axis=(1, 3))


def block_min(a):
    return _blocks(a).min(axis=(1, 3))


def cell_table(water, trans, years, res=20.0, target_thr=0.05) -> pd.DataFrame:
    """water: (Y,H,W) bool; trans: output of erosion.transitions; years: list of ints."""
    rows = []
    idx = {y: i for i, y in enumerate(years)}
    tr_years = sorted(trans)
    for y in years[2:]:                          # need stable land => y>=years[1]; e1 => transition y-1 exists
        if (y - 1) not in trans:
            continue
        i = idx[y]
        land = ~water[i]
        stable = land & ~water[i - 1]
        # distance (m) from land pixels to nearest water
        dist = ndi.distance_transform_edt(land) * res
        dist_masked = np.where(stable, dist, np.inf)
        dmin = block_min(dist_masked)
        w2 = ndi.uniform_filter(water[i].astype("float32"), size=101)
        w2_prev = ndi.uniform_filter(water[i - 1].astype("float32"), size=51)
        w1 = ndi.uniform_filter(water[i].astype("float32"), size=51)
        cy, cx = CELL // 2, CELL // 2
        def center(a):
            b = _blocks(a)
            return b[:, cy, :, cx]
        water2km = center(w2)
        dwater1km = center(w1 - w2_prev)
        e1 = block_mean(trans[y - 1]["eroded"])
        e2 = block_mean(trans[y - 2]["eroded"]) if (y - 2) in trans else np.full_like(e1, np.nan)
        ecum = np.nanmean(np.stack([block_mean(trans[t]["eroded"]) for t in tr_years if t < y]), axis=0)
        acc1km = center(ndi.uniform_filter(trans[y - 1]["accreted"].astype("float32"), size=51))
        stable_frac = block_mean(stable)
        if y in trans:
            tgt = block_mean(trans[y]["eroded"])
            comparable = block_mean(trans[y]["comparable"]) > 0.9
        else:
            tgt = np.full_like(e1, np.nan); comparable = np.ones_like(e1, bool)
        cand = (stable_frac >= 0.10) & (dmin <= 1000) & comparable
        r, c = np.nonzero(cand)
        df = pd.DataFrame(dict(year=y, row=r, col=c, dmin=dmin[r, c], water2km=water2km[r, c], dwater1km=dwater1km[r, c],
                               e1=e1[r, c], e2=e2[r, c], ecum=ecum[r, c], acc1km=acc1km[r, c], stable_frac=stable_frac[r, c],
                               eroded_frac=tgt[r, c]))
        df["y"] = np.where(df["eroded_frac"].notna(), (df["eroded_frac"] >= target_thr).astype(float), np.nan)
        rows.append(df)
    return pd.concat(rows, ignore_index=True)
