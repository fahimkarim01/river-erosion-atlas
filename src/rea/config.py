"""Study area and constants. One reach of the Jamuna (Brahmaputra) around Sirajganj / Kazipur / Bhuapur."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
RESULTS = ROOT / "results"

BBOX = [89.55, 24.25, 89.95, 24.75]     # lon_min, lat_min, lon_max, lat_max
CRS = "EPSG:32645"                      # UTM 45N (metres)
RES = 20                                # metres per pixel (SWIR bands are natively 20 m)
YEARS = list(range(2017, 2027))         # dry seasons with Sentinel-2 L2A coverage (2016 has none)
SEASON = ("01-01", "03-31")             # dry season: river at its lowest, little cloud
N_DATES = 5                             # clearest image dates composited per season
CLOUD_MAX = 20                          # tile-level cloud cover cap (%)
SCL_BAD = (0, 1, 3, 8, 9, 10)           # nodata, defective, cloud shadow, cloud, cirrus
STAC_URL = "https://earth-search.aws.element84.com/v1"
