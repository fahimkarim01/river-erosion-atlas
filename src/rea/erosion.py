"""Erosion / accretion between consecutive dry seasons, population exposure, upazila attribution.

Definitions (dry season y -> dry season y+1, i.e. one monsoon in between)
  stable land(y)  : land in dry seasons y AND y-1   (excludes ephemeral sandbars that just emerged)
  eroded(y)       : stable land(y) that is river water in dry season y+1
  accreted(y)     : water in dry season y that is land in y+1
Thin slivers (< MIN_WIDTH_PX wide) are removed: Sentinel-2 geolocation error is ~10 m, so
retreat below ~2 pixels (40 m) is not reliably detectable. Results therefore *under*-count.
"""
from __future__ import annotations

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import Resampling, reproject
from scipy import ndimage as ndi
from skimage.morphology import binary_opening, remove_small_objects, square

from .config import CRS, DERIVED, RAW, RES

PX_HA = RES * RES / 1e4
MIN_WIDTH_PX = 3
MIN_AREA_PX = 12  # 0.48 ha


def _clean(m: np.ndarray) -> np.ndarray:
    m = binary_opening(m, square(MIN_WIDTH_PX))
    return remove_small_objects(m, MIN_AREA_PX)


def transitions(water: np.ndarray, valid: np.ndarray, years: list[int]):
    """Return dict year -> (eroded, accreted, stable, comparable) boolean arrays, y = 2nd..last-1."""
    out = {}
    for i in range(1, len(years) - 1):
        y = years[i]
        ok = valid[i - 1] & valid[i] & valid[i + 1]
        land_prev, land_now, land_next = ~water[i - 1], ~water[i], ~water[i + 1]
        stable = land_prev & land_now & ok
        eroded = _clean(stable & water[i + 1])
        accreted = _clean(water[i] & land_next & ok)
        out[y] = dict(eroded=eroded, accreted=accreted, stable=stable, comparable=ok)
    return out


def population_on_grid(shape, transform) -> np.ndarray:
    """WorldPop 2020 (100 m) resampled onto our 20 m grid, people per 20 m pixel."""
    src_path = RAW / "worldpop_bgd_2020.tif"
    dst = np.zeros(shape, dtype="float32")
    with rasterio.open(src_path) as src:
        reproject(rasterio.band(src, 1), dst, dst_transform=transform, dst_crs=CRS, resampling=Resampling.average,
                  src_nodata=src.nodata, dst_nodata=0)
    dst = np.where(np.isfinite(dst) & (dst > 0), dst, 0)  # WorldPop people per 100 m cell -> averaged
    return dst / 25.0  # 100 m cell = 25 pixels of 20 m ; average preserves density, so divide by 25


def upazila_raster(shape, transform) -> tuple[np.ndarray, list[dict]]:
    import geopandas as gpd
    g = gpd.read_file(RAW / "bgd_adm3.geojson").to_crs(CRS)
    from shapely.geometry import box
    h, w = shape
    x0, y0 = transform * (0, 0); x1, y1 = transform * (w, h)
    g = g[g.intersects(box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))].reset_index(drop=True)
    names = [dict(id=i + 1, name=str(r.get("shapeName")), ) for i, r in g.iterrows()]
    ras = rasterize([(geom, i + 1) for i, geom in enumerate(g.geometry)], out_shape=shape, transform=transform, fill=0, dtype="int16")
    return ras, names
