import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rea.erosion import transitions  # noqa: E402
from rea.water import main_system  # noqa: E402

YEARS = [2017, 2018, 2019, 2020]


def stack(rows):
    """rows: list of 2D bool water arrays, one per year"""
    return np.stack(rows), np.ones((len(rows),) + rows[0].shape, bool)


def block(h=40, w=60):
    return np.zeros((h, w), bool)


def test_stable_land_lost_to_river_is_erosion():
    a, b, c, d = block(), block(), block(), block()
    for m in (c, d):
        m[:, 30:] = True          # river takes the right half from 2019
    water, valid = stack([a, b, c, d])
    t = transitions(water, valid, YEARS)
    assert t[2018]["eroded"].sum() > 0       # land in 2017+2018, water in 2019
    assert t[2019]["eroded"].sum() == 0      # already water


def test_new_sandbar_is_not_stable_land():
    a, b, c, d = block(), block(), block(), block()
    for m in (a, b):
        m[:, 20:] = True                     # river in 2017, 2018 ...
    b[:, 20:40] = False                      # ... sandbar appears in 2018 only
    c[:, 20:] = True                         # ... and is submerged again in 2019
    d[:, 20:] = True
    water, valid = stack([a, b, c, d])
    t = transitions(water, valid, YEARS)
    assert t[2018]["eroded"].sum() == 0      # land for one season only -> not counted as erosion


def test_thin_slivers_are_dropped():
    a, b, c, d = block(), block(), block(), block()
    c[:, 30] = True                          # a 1-pixel-wide change is within geolocation error
    water, valid = stack([a, b, c, d])
    assert transitions(water, valid, YEARS)[2018]["eroded"].sum() == 0


def test_main_system_keeps_only_largest_body():
    w = block(100, 100)
    w[:, 10:30] = True                       # big river
    w[50:55, 70:75] = True                   # isolated pond
    out = main_system(w)
    assert out[:, 10:30].all() and not out[50:55, 70:75].any()
