# Jamuna Riverbank Erosion Atlas

Satellite-derived measurement of riverbank erosion on the Jamuna (Brahmaputra) between Sirajganj, Kazipur and Bhuapur in Bangladesh, 2018–2026, with a back-tested forecast of where erosion is most likely in the next monsoon.

**Atlas:** https://fahimkarim01.github.io/river-erosion-atlas/

![Atlas preview](assets/preview.png)

## Overview

Riverbank erosion displaces many people in Bangladesh each year, but reusable pixel-level erosion data for individual river reaches is scarce. This project measures annual land loss from free Sentinel-2 imagery using a method that is simple to audit, estimates the population living near the lost land, and tests whether past satellite history predicts where the next loss will occur.

The study area is a single reach of about 40 km × 55 km.

## Key results

| Measure | Result |
|---|---|
| Confirmed land loss, 2018–2025 (seven monsoons) | 12,484 ha (about 1,780 ha a year) |
| Largest losses by upazila (confirmed ha) | Kazipur 3,583 · Sirajganj Sadar 2,573 · Bhuapur 1,647 |
| Sensitivity to the water threshold (±0.1) | Year ranking essentially unchanged (Spearman 0.98–1.00) |
| Forecast, average precision (random ≈ 0.18) | LightGBM 0.49 · logistic regression 0.48 · same place as last year 0.38 · closest to the river 0.35 |
| LightGBM minus "same place as last year" | +0.096 (95 % CI 0.070–0.121, spatial block bootstrap) |
| Land captured by the top 10 % of cells | 35 % (chance 10 %; same place as last year 27 %) |

The forecast is trained on earlier years only and evaluated on 2021–2025. The most informative features describe the channel itself: the share of river within 2 km and whether the channel is advancing.

### Confirmed versus provisional erosion

Only about 55 % of land that turns to river over one monsoon is still river a year later. The remainder is probably low land flooded by a higher dry-season water level. The headline figures therefore use *confirmed* erosion (still river in the following dry season); provisional values are shown alongside. The most recent period (2025–26) cannot yet be confirmed.

## Method

1. **Imagery.** Sentinel-2 L2A from the public Earth Search STAC catalog. For each dry season (January–March, 2017–2026) the five clearest dates are cloud-masked with the scene classification layer and reduced to a median MNDWI (green and SWIR) at 20 m. There is no L2A coverage for 2016.
2. **River mask.** One global threshold (pooled Otsu) for all years, since per-year thresholds would introduce artificial change. Small objects and holes are removed, and only the largest connected water body is kept so flooded rice fields are excluded.
3. **Erosion.** *Stable land* in year y is land in dry seasons y and y−1, which excludes sandbars that have just emerged. *Eroded* land is stable land that is river in y+1. *Confirmed* erosion is still river in y+2. Features narrower than 3 px (60 m) or smaller than 0.5 ha are removed. With roughly 10 m geolocation error, retreat below about 40 m cannot be detected reliably, so totals are conservative.
4. **Exposure.** WorldPop 2020 (100 m, constrained) resampled to the 20 m grid; places from geoBoundaries ADM3. A 2020 grid cannot represent people on land already lost, so exposure is reported from 2021 only.
5. **Forecast.** 500 m cells containing bank land within 1 km of the river. Features use earlier seasons only: distance to water, river share within 2 km, channel advance, last and cumulative erosion, nearby accretion. Label: at least 5 % of the cell's land eroded in the next monsoon. Rolling-origin evaluation on 2021–2025.
6. **Uncertainty.** Paired bootstrap over 5 km spatial blocks, because neighbouring cells are not independent.

## Limitations

- One reach of one river; not tested elsewhere.
- Dry-season water level differs between years and shifts the baseline.
- Population is a modelled 2020 grid. It indicates people near the bank, not people displaced.
- The forecast is a coarse screen: roughly 70 % of eroding cells lie outside the top 10 % flagged.
- Sentinel-2 is optical, so cloud limits the usable dates in each season.

## Getting started

```bash
pip install -r requirements.txt
python scripts/run_all.py      # downloads imagery (30–60 min) and runs the pipeline
python -m pytest tests
```

Seasons are cached as `data/raw/mndwi_<year>.npz`, so an interrupted download resumes where it stopped. The atlas in `docs/` is static and can be opened directly or served with GitHub Pages (branch `main`, folder `/docs`).

## Repository layout

```
src/rea/      water masks, erosion definitions, forecast features
scripts/      00 static downloads · 10 fetch seasons · 20 erosion statistics · 21 forecast · 22 export
tests/        erosion-definition tests (sandbars, slivers, river connectivity)
results/      CSV/JSON outputs used by the atlas
docs/         static atlas (index.html, app.js, style.css, img/, data/)
assets/       README preview
```

## Data and licences

Copernicus Sentinel-2 L2A (via Earth Search) · WorldPop (CC BY 4.0) · geoBoundaries ADM3 (CC BY 3.0 IGO).

## Author

Md. Fahim Karim · fahimkarim.aiub@gmail.com · [@fahimkarim01](https://github.com/fahimkarim01)

## License

MIT. See [LICENSE](LICENSE).
