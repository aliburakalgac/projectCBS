"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 5
30 m Düzenli Izgara Arazi Değeri (TL/m²) ve Fiyat Endeksi (Medyan = 100) Haritalama.

Girdiler:
  - models/active_model.joblib & models/model_registry.json
  - data/processed/regression_dataset.csv
  - data/rasters/*.tif
  - data/vectors/study_area_boundary.gpkg, neighborhoods.gpkg, osm_accessibility.gpkg, water_mask.gpkg

Çıktılar:
  - data/processed/grid_features_30m.parquet  (Web CBS'de 1 sn'de canlı yeniden tahmin için!)
  - data/processed/grid_predictions_30m.tif   (Tahmin edilen TL/m²)
  - data/processed/price_index_30m.tif        (Arazi Fiyat Endeksi, Medyan = 100)
  - data/vectors/neighborhood_index.gpkg      (Mahalle bazlı medyan TL/m² ve Endeks)
  - outputs/maps/04_arazi_degeri_isi_haritasi.png
  - outputs/maps/05_arazi_fiyat_endeksi_haritasi.png
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any

import joblib
import numpy as np
import pandas as pd
import yaml

from importlib.machinery import SourceFileLoader


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def generate_grid_and_maps(root: Path) -> None:
    import geopandas as gpd
    import matplotlib.pyplot as plt
    import rasterio
    from rasterio.transform import from_origin
    from shapely.geometry import Point

    # 03_extract_all_features içindeki yardımcı fonksiyonları yeniden kullan
    feat_mod = SourceFileLoader("feat_mod", str(root / "scripts" / "03_extract_all_features.py")).load_module()

    cfg = load_config(root)
    crs_proj = cfg["study_area"]["crs_projected"]
    res_m = int(cfg["study_area"]["grid_resolution_m"])
    district = cfg["study_area"]["district"]
    province = cfg["study_area"]["province"]

    proc_dir = root / "data" / "processed"
    vec_dir = root / "data" / "vectors"
    raster_dir = root / "data" / "rasters"
    map_dir = root / "outputs" / "maps"
    map_dir.mkdir(parents=True, exist_ok=True)

    boundary = gpd.read_file(vec_dir / "study_area_boundary.gpkg").to_crs(crs_proj)
    minx, miny, maxx, maxy = boundary.total_bounds

    xs_1d = np.arange(minx + res_m / 2, maxx, res_m)
    ys_1d = np.arange(maxy - res_m / 2, miny, -res_m)  # Kuzeyden güneye (raster satır sırası)
    xx, yy = np.meshgrid(xs_1d, ys_1d)
    grid_x = xx.ravel()
    grid_y = yy.ravel()

    print(f"[1/5] {res_m} m düzenli ızgara oluşturuluyor ({len(ys_1d)} x {len(xs_1d)} = {len(grid_x):,} aday hücre)...")
    grid_gdf = gpd.GeoDataFrame(
        {"x": grid_x, "y": grid_y, "row": np.repeat(np.arange(len(ys_1d)), len(xs_1d)), "col": np.tile(np.arange(len(xs_1d)), len(ys_1d))},
        geometry=gpd.points_from_xy(grid_x, grid_y),
        crs=crs_proj,
    )

    # İlçe sınırı içine kırp
    inside = gpd.sjoin(grid_gdf, boundary[["geometry"]], predicate="within", how="inner").drop(columns=["index_right"])

    # Su yüzeyi maskeleme (göl/deniz üzerine arsa tahmini yapma)
    water_path = vec_dir / "water_mask.gpkg"
    if water_path.exists():
        water = gpd.read_file(water_path).to_crs(crs_proj)
        if len(water) > 0:
            water_union = water.geometry.union_all() if hasattr(water.geometry, "union_all") else water.geometry.unary_union
            inside = inside[~inside.geometry.within(water_union)].copy()

    inside = inside.drop_duplicates(subset=["row", "col"]).reset_index(drop=True)
    if inside.empty:
        raise ValueError("Çalışma alanı içinde geçerli ızgara hücresi yok.")
    print(f"    Geçerli kara ızgara hücresi sayısı: {len(inside):,}")

    # Öznitelik matrisini çıkar
    print("[2/5] Izgara hücreleri için yerel GEE raster ve OSM uzaklıkları hesaplanıyor...")
    ix = inside["x"].to_numpy()
    iy = inside["y"].to_numpy()

    for col, _shp, fname, _unit, _src in feat_mod.RASTER_SPECS:
        tif_path = raster_dir / fname
        if tif_path.exists():
            inside[col] = np.round(feat_mod.raster_samples(tif_path, ix, iy, crs_proj), 4)

    osm_gpkg = vec_dir / "osm_accessibility.gpkg"
    if osm_gpkg.exists():
        for col, _shp, layer_name, _desc in feat_mod.OSM_SPECS:
            inside[col] = feat_mod.compute_nearest_distances(osm_gpkg, layer_name, ix, iy, crs_proj)

    # Referans parsel profili (eğitim verisindeki standart Konut/medyan değerler)
    train_df = pd.read_csv(proc_dir / "regression_dataset.csv")
    inside["imar_durumu"] = "Konut" if "Konut" in set(train_df["imar_durumu"].dropna()) else train_df["imar_durumu"].mode().iloc[0]
    inside["m2"] = float(train_df["m2"].median())
    inside["kaks_emsal"] = float(train_df["kaks_emsal"].median())
    inside["gabari"] = float(train_df["gabari"].median())
    inside["tapu_durumu"] = train_df["tapu_durumu"].mode().iloc[0]
    inside["kimden"] = train_df["kimden"].mode().iloc[0]

    # WGS84 enlem/boylam da ekle (Web haritasında hızlı görselleştirme için)
    inside_wgs = inside.to_crs("EPSG:4326")
    inside["latitude"] = np.round(inside_wgs.geometry.y.to_numpy(), 6)
    inside["longitude"] = np.round(inside_wgs.geometry.x.to_numpy(), 6)

    # Model tahmini
    print(f"[3/5] En iyi model ile {res_m} m arazi değeri ve Fiyat Endeksi (Medyan = 100) tahmin ediliyor...")
    model = joblib.load(root / "models" / "active_model.joblib")
    reg = json.loads((root / "models" / "model_registry.json").read_text(encoding="utf-8"))
    feat_cols = reg["feature_columns"]

    preds = np.clip(model.predict(inside[feat_cols]), a_min=0.0, a_max=None)
    median_val = float(np.median(preds))
    if not np.isfinite(preds).all() or median_val <= 0:
        raise ValueError("Model geçerli ve pozitif bir çalışma alanı medyanı üretmedi.")
    price_index = (preds / median_val) * 100.0

    inside["predicted_tl_m2"] = np.round(preds, 2)
    inside["price_index"] = np.round(price_index, 2)

    # Parquet kaydet (Web CBS canlı yeniden eğitim & senaryo motoru için)
    parquet_out = proc_dir / "grid_features_30m.parquet"
    inside.drop(columns=["geometry"]).to_parquet(parquet_out, index=False)
    print(f"    [OK] Izgara öznitelik matrisi kaydedildi: {parquet_out}")
    profile_columns = ["imar_durumu", "m2", "kaks_emsal", "gabari", "tapu_durumu", "kimden"]
    (proc_dir / "grid_summary.json").write_text(json.dumps({
        "resolution_m": res_m,
        "land_cells": len(inside),
        "median_tl_m2": median_val,
        "profile": inside[profile_columns].iloc[0].dropna().to_dict(),
    }, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    # GeoTIFF raster çıktıları
    nrows, ncols = len(ys_1d), len(xs_1d)
    val_arr = np.full((nrows, ncols), np.nan, dtype=np.float32)
    idx_arr = np.full((nrows, ncols), np.nan, dtype=np.float32)
    rows_i = inside["row"].to_numpy()
    cols_i = inside["col"].to_numpy()
    val_arr[rows_i, cols_i] = inside["predicted_tl_m2"].to_numpy(dtype=np.float32)
    idx_arr[rows_i, cols_i] = inside["price_index"].to_numpy(dtype=np.float32)

    transform = from_origin(minx, maxy, res_m, res_m)
    profile = {
        "driver": "GTiff",
        "height": nrows,
        "width": ncols,
        "count": 1,
        "dtype": "float32",
        "crs": crs_proj,
        "transform": transform,
        "nodata": np.nan,
        "compress": "LZW",
    }
    with rasterio.open(proc_dir / "grid_predictions_30m.tif", "w", **profile) as dst:
        dst.write(val_arr, 1)
    with rasterio.open(proc_dir / "price_index_30m.tif", "w", **profile) as dst:
        dst.write(idx_arr, 1)

    # Mahalle bazlı endeks (neighborhoods.gpkg varsa)
    print("[4/5] Mahalle bazlı Fiyat Endeksi hesaplanıyor...")
    nbhd_path = vec_dir / "neighborhoods.gpkg"
    if nbhd_path.exists():
        nbhd = gpd.read_file(nbhd_path).to_crs(crs_proj)
        if len(nbhd) > 0:
            joined = gpd.sjoin(inside[["predicted_tl_m2", "price_index", "geometry"]], nbhd[["geometry"]], predicate="within", how="inner")
            agg = joined.groupby("index_right").agg(
                median_tl_m2=("predicted_tl_m2", "median"),
                mean_tl_m2=("predicted_tl_m2", "mean"),
                price_index=("price_index", "median"),
                cell_count=("predicted_tl_m2", "count"),
            )
            nbhd_out = nbhd.join(agg).dropna(subset=["median_tl_m2"]).copy()
            nbhd_out.to_file(vec_dir / "neighborhood_index.gpkg", driver="GPKG")
            print(f"    [OK] {len(nbhd_out)} mahalle için endeks kaydedildi.")

    # 5. Kartografik Isı Haritası ve Fiyat Endeksi Haritası (300 DPI)
    print("[5/5] 300 DPI kartografik ısı ve fiyat endeksi haritaları üretiliyor...")
    extent = [minx, minx + ncols * res_m, maxy - nrows * res_m, maxy]

    for arr, cmap, title, cbar_label, out_name in [
        (
            val_arr, "YlOrRd",
            f"Tahmini Arazi Değeri Isı Haritası (TL/m²) — {district} ({province})\n"
            f"Çözünürlük: {res_m} m | Çalışma alanı medyanı: {median_val:,.0f} TL/m² | Projeksiyon: {crs_proj}",
            "Tahmini Birim Değer (TL/m²)",
            "04_arazi_degeri_isi_haritasi.png",
        ),
        (
            idx_arr, "RdYlGn_r",
            f"Arazi Fiyat Endeksi Haritası (Çalışma Alanı Medyanı = 100) — {district} ({province})\n"
            f"100 = Çalışma alanı medyanı ({median_val:,.0f} TL/m²) | Projeksiyon: {crs_proj}",
            "Arazi Fiyat Endeksi (Medyan = 100)",
            "05_arazi_fiyat_endeksi_haritasi.png",
        ),
    ]:
        fig, ax = plt.subplots(figsize=(10, 8), dpi=300)
        vmin, vmax = np.nanpercentile(arr, [2, 98])
        im = ax.imshow(arr, cmap=cmap, extent=extent, origin="upper", vmin=vmin, vmax=vmax)
        boundary.boundary.plot(ax=ax, color="black", linewidth=1.2)
        cbar = plt.colorbar(im, ax=ax, shrink=0.82)
        cbar.set_label(cbar_label, fontsize=10, fontweight="bold")
        ax.set_title(title, fontsize=11, fontweight="bold", pad=12)
        ax.set_xlabel("Doğu / Easting (m)")
        ax.set_ylabel("Kuzey / Northing (m)")
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.annotate(
            "K", xy=(0.95, 0.94), xytext=(0.95, 0.85),
            xycoords="axes fraction", textcoords="axes fraction",
            ha="center", va="center", fontsize=12, fontweight="bold",
            arrowprops=dict(facecolor="black", width=4, headwidth=12),
        )
        plt.tight_layout()
        plt.savefig(map_dir / out_name, dpi=300)
        plt.close(fig)

    print(f"[OK] Modül 5 tamamlandı. Medyan tahmini değer: {median_val:,.2f} TL/m²")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    generate_grid_and_maps(project_root)
