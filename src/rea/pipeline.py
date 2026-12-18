from __future__ import annotations
import warnings
warnings.filterwarnings("ignore")
from .config import YEARS
from .water import corridor, load_stack, pooled_threshold
from .erosion import transitions


def run(thr_shift: float = 0.0):
    thr = pooled_threshold() + thr_shift
    water, valid, tf, thr, dates = load_stack(thr)
    corr = corridor(water)
    tr = transitions(water, valid, YEARS)
    for y in tr:
        for k in ("eroded", "accreted", "stable"):
            tr[y][k] &= corr
    return water, valid, tf, thr, dates, corr, tr
