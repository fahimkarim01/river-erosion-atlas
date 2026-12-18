"""Water masks from the cached dry-season MNDWI composites."""
from __future__ import annotations

import numpy as np
from affine import Affine
from scipy import ndimage as ndi
from skimage.filters import threshold_otsu
from skimage.morphology import binary_dilation, disk, remove_small_holes, remove_small_objects

from .config import RAW, YEARS


def load_year(year: int):
    z = np.load(RAW / f"mndwi_{year}.npz")
    return z["mndwi"].astype("float32"), z["nvalid"], Affine(*z["transform"]), [str(d) for d in z["dates"]]


def pooled_threshold(years=YEARS, sample=400_000, seed=0) -> float:
    """One global MNDWI threshold for all years (per-year thresholds would fake change)."""
    rng = np.random.default_rng(seed)
    vals = []
    for y in years:
        m, nv, _, _ = load_year(y)
        v = m[(nv > 0) & np.isfinite(m)]
        vals.append(rng.choice(v, size=min(sample // len(years), v.size), replace=False))
    return float(threshold_otsu(np.concatenate(vals)))


def water_mask(mndwi: np.ndarray, valid: np.ndarray, thr: float, min_px: int = 25):
    """Boolean water, boolean valid. Small blobs/holes (< min_px*400 m^2 = 1 ha) are cleaned."""
    water = (mndwi > thr) & valid
    water = remove_small_objects(water, min_px)
    water = remove_small_holes(water, min_px)
    return water & valid


def load_stack(thr: float | None = None, min_valid: int = 1):
    thr = pooled_threshold() if thr is None else thr
    W, V, tf, dates = [], [], None, {}
    for y in YEARS:
        m, nv, tf, d = load_year(y)
        valid = (nv >= min_valid) & np.isfinite(m)
        W.append(main_system(water_mask(np.nan_to_num(m, nan=-1), valid, thr)))
        V.append(valid)
        dates[y] = d
    return np.stack(W), np.stack(V), tf, thr, dates


JOIN_PX = 2              # bridge 1-2 px gaps when deciding connectivity
CORRIDOR_PX = 100        # 2 km corridor around the river system


def main_system(water: np.ndarray) -> np.ndarray:
    """Keep only the largest connected water body = the braided river (drops flooded fields and ponds)."""
    joined = binary_dilation(water, disk(JOIN_PX))
    lab, n = ndi.label(joined)
    if n == 0:
        return water
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    return water & (lab == sizes.argmax())


def corridor(water_stack: np.ndarray) -> np.ndarray:
    """Union of the river system over all years, widened by 2 km. Analysis is restricted to it."""
    union = water_stack.any(axis=0)
    return ndi.distance_transform_edt(~union) <= CORRIDOR_PX
