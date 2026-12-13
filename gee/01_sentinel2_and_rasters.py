"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri — Final Projesi
Google Earth Engine (GEE) Python API (earthengine-api) Export Betiği.

Not: GEE Web Code Editor (JavaScript) tercih ediyorsanız `gee/01_sentinel2_and_rasters.js`
dosyasını kullanabilirsiniz. Python üzerinden Google Drive export başlatmak isterseniz:
    pip install earthengine-api
    earthengine authenticate
    python gee/01_sentinel2_and_rasters.py --project SIZIN_GEE_CLOUD_PROJE_ADINIZ
"""

from __future__ import annotations

import argparse
import json

import geopandas as gpd
from pathlib import Path
import yaml


def load_config(root: Path) -> dict:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def start_gee_exports(gee_project: str, district_name: str, utm_epsg: str, drive_folder: str = "CBS_Final_Rasters") -> None:
    try:
        import ee
    except ImportError as exc:
        raise SystemExit("earthengine-api kurulu değil. Kurmak için: pip install earthengine-api") from exc

    ee.Initialize(project=gee_project)

    boundary_path = Path(__file__).resolve().parent.parent / "data" / "vectors" / "study_area_boundary.gpkg"
    if not boundary_path.is_file():
        raise FileNotFoundError("Önce OSM çalışma alanı sınırını üretin.")
    boundary = gpd.read_file(boundary_path).to_crs("EPSG:4326")
    geometry = json.loads(gpd.GeoSeries([boundary.geometry.union_all()], crs=4326).to_json())["features"][0]["geometry"]
    roi = ee.Geometry(geometry, "EPSG:4326", geodesic=False)
    print(f"[OK] Ortak OSM çalışma alanı sınırı: {district_name}")

    s2_start, s2_end = "2026-06-01", "2026-11-26"

    def mask_s2_clouds(img):
        qa = img.select("QA60")
        mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
        return img.updateMask(mask).divide(10000).copyProperties(img, ["system:time_start"])

    s2_col = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(roi)
        .filterDate(s2_start, s2_end)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 15))
        .map(mask_s2_clouds)
    )
    dates = s2_col.aggregate_array("system:time_start").map(lambda t: ee.Date(t).format("YYYY-MM-dd")).getInfo()
    print(f"[OK] Kullanılan Sentinel-2 sahne sayısı: {len(dates)} | Tarihler: {sorted(set(dates))}")

    if not dates:
        raise ValueError("Seçilen aralık ve çalışma alanında Sentinel-2 sahnesi bulunamadı.")
    s2_med = s2_col.median().setDefaultProjection(utm_epsg, None, 20).clip(roi)
    k150 = ee.Kernel.circle(radius=150, units="meters")
    k250 = ee.Kernel.circle(radius=250, units="meters")

    ndvi_m = s2_med.normalizedDifference(["B8", "B4"]).reduceNeighborhood(ee.Reducer.mean(), k150).toFloat()
    ndbi_m = s2_med.normalizedDifference(["B11", "B8"]).reduceNeighborhood(ee.Reducer.mean(), k150).toFloat()
    mndwi_m = s2_med.normalizedDifference(["B3", "B11"]).reduceNeighborhood(ee.Reducer.mean(), k150).toFloat()

    viirs = (
        ee.ImageCollection("NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG")
        .filterBounds(roi)
        .filterDate("2025-01-01", "2026-11-01")
        .select("avg_rad")
        .median()
        .clip(roi)
        .toFloat()
    )

    dem_collection = ee.ImageCollection("COPERNICUS/DEM/GLO30").filterBounds(roi).select("DEM")
    dem_projection = ee.Image(dem_collection.first()).projection()
    dem = dem_collection.mosaic().setDefaultProjection(dem_projection).toFloat()
    slope = ee.Terrain.slope(dem).clip(roi).toFloat()

    wc = ee.Image(ee.ImageCollection("ESA/WorldCover/v200").first()).select("Map").clip(roi)
    lc_mode = wc.reduceNeighborhood(ee.Reducer.mode(), k150).toInt16()
    built_ratio = wc.eq(50).toFloat().reduceNeighborhood(ee.Reducer.mean(), k250).toFloat()

    dw20 = ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1").filterBounds(roi).filterDate("2020-01-01", "2020-12-31").select("built").mean().clip(roi)
    dw26 = ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1").filterBounds(roi).filterDate("2025-06-01", "2026-11-01").select("built").mean().clip(roi)
    built_chg = dw26.subtract(dw20).setDefaultProjection(utm_epsg, None, 30).reduceNeighborhood(ee.Reducer.mean(), k250).toFloat()

    s2_rgb = s2_med.select(["B4", "B3", "B2"]).visualize(min=0.0, max=0.3).clip(roi)

    exports = [
        (s2_rgb, "s2_rgb_10m", 10),
        (ndvi_m, "ndvi_mean_150m", 30),
        (ndbi_m, "ndbi_mean_150m", 30),
        (mndwi_m, "mndwi_mean_150m", 30),
        (viirs, "viirs_nightlights", 30),
        (dem, "elevation_30m", 30),
        (slope, "slope_deg_30m", 30),
        (lc_mode, "landcover_mode_150m", 30),
        (built_ratio, "builtup_ratio_250m", 30),
        (built_chg, "builtup_change_2020_2026", 30),
    ]

    for img, name, scale in exports:
        task = ee.batch.Export.image.toDrive(
            image=img.unmask(0 if scale == 10 else -9999, False),
            description=name,
            folder=drive_folder,
            fileNamePrefix=name,
            region=roi,
            crsTransform=[scale, 0, 0, 0, -scale, 0],
            crs=utm_epsg,
            maxPixels=int(1e10),
            fileFormat="GeoTIFF",
            formatOptions={"cloudOptimized": True, "noData": 0 if scale == 10 else -9999},
        )
        task.start()
        print(f"    [BAŞLATILDI] {name} ({scale}m, {utm_epsg})")

    print(f"[OK] 10 görev Google Drive '{drive_folder}' klasörüne aktarılmak üzere başlatıldı.")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root)
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="GEE Cloud Project ID")
    parser.add_argument("--district", default=cfg["study_area"]["district"])
    parser.add_argument("--crs", default=cfg["study_area"]["crs_projected"])
    args = parser.parse_args()
    start_gee_exports(args.project, args.district, args.crs)
