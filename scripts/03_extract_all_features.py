"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 2B & 3A
Yerel GEE Raster + Yerel OSM Vektör Öznitelik Çıkarımı ve
Mekânsal Regresyon Veri Seti Üretici (Adım 3 & Adım 4).

Girdiler:
  - data/processed/value_points.geojson
  - data/rasters/*.tif (GEE'den indirilen yerel 30m UTM katmanları)
  - data/vectors/osm_accessibility.gpkg

Çıktılar:
  - data/processed/value_points.gpkg
  - data/processed/value_points.shp (.shp, .shx, .dbf, .prj, .cpg tam takım!)
  - data/processed/regression_dataset.csv
  - data/processed/data_dictionary.md
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.modules.local_gis import build_distance_index, nearest_distances, raster_samples


RASTER_SPECS: List[Tuple[str, str, str, str, str]] = [
    # (sütun_adı, shp_kısa_ad, dosya_adı, birim, kaynak_ve_çözünürlük)
    ("ndvi_mean", "ndvi_m", "ndvi_mean_150m.tif", "indeks (-1..1)", "GEE COPERNICUS/S2_SR_HARMONIZED, 10m (150m ort.)"),
    ("ndbi_mean", "ndbi_m", "ndbi_mean_150m.tif", "indeks (-1..1)", "GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.)"),
    ("mndwi_mean", "mndwi_m", "mndwi_mean_150m.tif", "indeks (-1..1)", "GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.)"),
    ("viirs_light", "viirs_m", "viirs_nightlights.tif", "nW/cm²/sr", "GEE NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG, ~463m (dönem medyanı, yerel piksel)"),
    ("elevation", "elev_m", "elevation_30m.tif", "metre (m)", "GEE COPERNICUS/DEM/GLO30, 30m (yerel piksel)"),
    ("slope_deg", "slope_d", "slope_deg_30m.tif", "derece (°)", "GEE Copernicus GLO-30 DEM Türevi, 30m (yerel piksel)"),
    ("land_cover", "land_cov", "landcover_mode_150m.tif", "sınıf kodu", "GEE ESA/WorldCover/v200/2021, 10m (150m mod)"),
    ("builtup_ratio", "built_rt", "builtup_ratio_250m.tif", "oran (0..1)", "GEE ESA/WorldCover/v200 Sınıf 50, 10m (250m ort.)"),
    ("builtup_chg", "built_ch", "builtup_change_2020_2026.tif", "olasılık farkı", "GEE GOOGLE/DYNAMICWORLD/V1 (2025-26 vs 2020), 10m (250m ort.)"),
]

OSM_SPECS: List[Tuple[str, str, str, str]] = [
    # (sütun_adı, shp_kısa_ad, gpkg_layer, açıklama)
    ("dist_center", "d_center", "city_center", "İlçe/şehir merkezine Öklid uzaklığı (m)"),
    ("dist_road", "d_road", "main_roads", "En yakın ana yola uzaklık (m)"),
    ("dist_transit", "d_trans", "transit", "En yakın toplu taşıma durağı/istasyonuna uzaklık (m)"),
    ("dist_school", "d_school", "schools", "En yakın okula uzaklık (m)"),
    ("dist_hosp", "d_hosp", "hospitals", "En yakın hastane/sağlık tesisine uzaklık (m)"),
    ("dist_park", "d_park", "parks", "En yakın park/yeşil alana uzaklık (m)"),
    ("dist_water", "d_water", "water", "En yakın kıyı/göl/nehre uzaklık (m)"),
]


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def compute_nearest_distances(osm_gpkg: Path, layer_name: str, xs: np.ndarray, ys: np.ndarray, crs_proj: str) -> np.ndarray:
    index = build_distance_index(osm_gpkg, layer_name, crs_proj)
    return nearest_distances(index, xs, ys)


def write_data_dictionary(root: Path, cfg: Dict[str, Any], osm_meta: Dict[str, Any], present_cols: List[str]) -> None:
    s2_date = cfg["study_area"]["sentinel2_image_date"]
    osm_date = osm_meta.get("download_date", "Belirtilecek")
    crs_proj = cfg["study_area"]["crs_projected"]
    pub_start = cfg["study_area"].get("listing_publication_start")
    pub_end = cfg["study_area"].get("listing_publication_end")
    listing_date_range = f"{pub_start} – {pub_end}" if (pub_start and pub_end) else "Son ~2 ay"

    lines = [
        "# Veri Sözlüğü (`data_dictionary.md`)",
        "",
        f"> **Proje:** {cfg['project']['title']}  ",
        f"> **Ders / Danışman:** {cfg['project']['course_code_primary']} / {cfg['project']['course_code_secondary']} — {cfg['project']['advisor']}  ",
        f"> **Çalışma Alanı:** {cfg['study_area']['district']} / {cfg['study_area']['province']}  ",
        f"> **Projeksiyon Sistemleri:** Coğrafi `EPSG:4326` (WGS84) ve Projeksiyonlu `{crs_proj}` (UTM Metre)",
        "",
        "| Sütun Adı (`.csv`/`.gpkg`) | `.shp` Kısa Adı | Tip | Birim | Kaynak | Tarih | Çözünürlük |",
        "|---|---|---|---|---|---|---|",
        f"| `ilan_no` | `ilan_no` | Metin | Anonim ID | Türetilmiş (`PARSEL_0001`..) | {cfg['study_area']['listing_collection_end']} | Parsel |",
        f"| `ilan_tarihi` | `ilan_trh` | Tarih | YYYY-AA-GG | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `latitude` | `latitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | {cfg['study_area']['listing_collection_end']} | Parsel |",
        f"| `longitude` | `longitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | {cfg['study_area']['listing_collection_end']} | Parsel |",
        f"| `x` | `x` | Sayısal | Metre (m) | `{crs_proj}` Doğu (Easting) | {cfg['study_area']['listing_collection_end']} | Parsel |",
        f"| `y` | `y` | Sayısal | Metre (m) | `{crs_proj}` Kuzey (Northing) | {cfg['study_area']['listing_collection_end']} | Parsel |",
        f"| `fiyat_tl` | `fiyat_tl` | Sayısal | TL | Emlak İlanları (Model Girdisi DEĞİL) | {listing_date_range} | Parsel |",
        f"| `unit_tl_m2` | `unit_m2` | Sayısal | **TL/m² (HEDEF)** | `Fiyat / m²` | {listing_date_range} | Parsel |",
        f"| `imar_durumu` | `imar_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `m2` | `alan_m2` | Sayısal | m² | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `kaks_emsal` | `emsal` | Sayısal | Oran | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `gabari` | `gabari` | Sayısal | Metre (m) | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `tapu_durumu` | `tapu_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
        f"| `kimden` | `kimden` | Kategorik | Sınıf | Emlak İlanları (Manuel) | {listing_date_range} | Parsel |",
    ]

    raster_dates = {
        "viirs_light": "2025-01 – 2026-10",
        "elevation": "Copernicus GLO-30, 2011–2015 kaynak ölçümleri",
        "slope_deg": "DEM ile aynı",
        "land_cover": "2021",
        "builtup_ratio": "2021",
        "builtup_chg": "2020 ve 2025-06 – 2026-10",
    }
    for col, shp_col, _fname, unit, src in RASTER_SPECS:
        if col in present_cols:
            lines.append(f"| `{col}` | `{shp_col}` | Sayısal | {unit} | {src} | {raster_dates.get(col, s2_date)} | 30 m çıktı (UTM) |")

    for col, shp_col, _layer, desc in OSM_SPECS:
        if col in present_cols:
            lines.append(f"| `{col}` | `{shp_col}` | Sayısal | Metre (m) | OpenStreetMap ({desc}) | {osm_date} | Vektör (`{crs_proj}`) |")

    out_md = root / "data" / "processed" / "data_dictionary.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Veri sözlüğü oluşturuldu: {out_md}")


def run_feature_extraction(root: Path) -> None:
    import geopandas as gpd

    cfg = load_config(root)
    crs_proj = cfg["study_area"]["crs_projected"]
    proc_dir = root / "data" / "processed"
    raster_dir = root / "data" / "rasters"
    vec_dir = root / "data" / "vectors"

    vp_path = proc_dir / "value_points.geojson"
    if not vp_path.exists():
        raise FileNotFoundError(f"Önce Modül 1 çalıştırılmalı: {vp_path} bulunamadı.")

    gdf = gpd.read_file(vp_path)
    gdf_utm = gdf.to_crs(crs_proj)
    xs = gdf_utm.geometry.x.to_numpy()
    ys = gdf_utm.geometry.y.to_numpy()

    # 1. GEE Yerel Raster Örneklemesi
    print("[1/4] Yerel GEE raster katmanları örnekleniyor...")
    raster_columns = []
    for col, _shp, fname, _unit, _src in RASTER_SPECS:
        tif_path = raster_dir / fname
        if tif_path.exists():
            gdf[col] = np.round(raster_samples(tif_path, xs, ys, crs_proj), 4)
            raster_columns.append(col)
            print(f"    [OK] {col} <- {fname}")
        else:
            raise FileNotFoundError(f"GEE rasterı eksik: {fname}")

    # 2. Yerel OSM Erişilebilirlik Uzaklıkları
    print("[2/4] Yerel OSM vektör uzaklıkları hesaplanıyor...")
    osm_gpkg = vec_dir / "osm_accessibility.gpkg"
    osm_columns = []
    if osm_gpkg.exists():
        for col, _shp, layer_name, _desc in OSM_SPECS:
            gdf[col] = compute_nearest_distances(osm_gpkg, layer_name, xs, ys, crs_proj)
            if gdf[col].notna().any():
                osm_columns.append(col)
                print(f"    [OK] {col} (medyan={gdf[col].median():.1f} m)")
    else:
        raise FileNotFoundError(f"OSM GeoPackage eksik: {osm_gpkg}")

    listing_columns = ["imar_durumu", "kaks_emsal", "gabari", "m2", "tapu_durumu", "kimden"]
    usable = [col for col in listing_columns + raster_columns + osm_columns if gdf[col].notna().any()]
    total_features = len(usable)
    for col in listing_columns + raster_columns + [x[0] for x in OSM_SPECS]:
        print(f"    {col}: %{100 * gdf[col].isna().mean():.1f} eksik")
    if total_features < 15 or not any(col in usable for col in raster_columns) or not osm_columns:
        raise ValueError(f"Üç kaynaktan en az 15 kullanılabilir öznitelik gerekli. Bulunan: {total_features}.")
    print(f"[3/4] Toplam hazırlanan öznitelik sayısı: {total_features} (Yönerge alt sınırı: 15)")

    # 3. Zorunlu Çıktılar: value_points.gpkg, value_points.shp, regression_dataset.csv
    gpkg_out = proc_dir / "value_points.gpkg"
    shp_out = proc_dir / "value_points.shp"
    csv_out = proc_dir / "regression_dataset.csv"

    gdf.to_file(gpkg_out, driver="GPKG")

    # Shapefile için 10 karakter sütun adı eşlemesi
    rename_map = {
        "ilan_tarihi": "ilan_trh",
        "unit_tl_m2": "unit_m2",
        "imar_durumu": "imar_drm",
        "m2": "alan_m2",
        "kaks_emsal": "emsal",
        "tapu_durumu": "tapu_drm",
    }
    for col, shp_col, *_ in RASTER_SPECS:
        rename_map[col] = shp_col
    for col, shp_col, *_ in OSM_SPECS:
        rename_map[col] = shp_col

    gdf_shp = gdf.rename(columns={k: v for k, v in rename_map.items() if k in gdf.columns})
    gdf_shp["ilan_trh"] = gdf_shp["ilan_trh"].astype(str)
    gdf_shp.to_file(shp_out, driver="ESRI Shapefile", encoding="utf-8")
    (proc_dir / "value_points.cpg").write_text("UTF-8", encoding="ascii")

    # regression_dataset.csv (yönergedeki zorunlu sütun sırasıyla)
    lead_cols = ["ilan_no", "latitude", "longitude", "x", "y", "unit_tl_m2"]
    other_cols = [c for c in gdf.columns if c not in lead_cols and c != "geometry"]
    gdf[lead_cols + other_cols].to_csv(csv_out, index=False, encoding="utf-8-sig")

    osm_meta = {}
    meta_path = vec_dir / "osm_metadata.json"
    if meta_path.exists():
        osm_meta = json.loads(meta_path.read_text(encoding="utf-8"))

    write_data_dictionary(root, cfg, osm_meta, list(gdf.columns))
    print(f"[4/4] Adım 4 dosyaları üretildi:\n      - {gpkg_out}\n      - {shp_out}\n      - {csv_out}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    run_feature_extraction(project_root)
