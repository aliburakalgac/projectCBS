"""
Yeni Veri Yükleme Doğrulayıcısı (CSV / GeoJSON) ve Canlı Model Yeniden Eğitim Motoru.

Zorunlu Özellikler (Yönerge Sayfa 3):
  - Şablona uygun CSV veya GeoJSON yükleme
  - Sütun, veri tipi ve koordinat (ilçe sınırları içi) doğrulaması + açık Türkçe hata mesajları
  - Yüklenen verilerle modeli yeniden eğitme, tahmini yeniden çalıştırma, harita & fiyat endeksini
    güncelleme, güncelleme öncesi ve sonrası doğruluk (R², RMSE), model sürümü ve tarihini gösterme.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Dict, Any, List, Tuple

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.cluster import KMeans
from sklearn.metrics import r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold

from .listing_schema import LISTING_CATEGORIES
from .local_gis import LocalGISEngine, OSM_LAYERS, RASTER_FILES


REQUIRED_UPLOAD_COLS = ["imar_durumu", "m2", "latitude", "longitude"]
LISTING_FIELDS = {"ilan_tarihi", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2",
                  "kaks_emsal", "gabari", "tapu_durumu", "kimden", "latitude", "longitude"}


def parse_uploaded_file(file_bytes: bytes, filename: str) -> Tuple[pd.DataFrame | None, List[str]]:
    errors: List[str] = []
    lower = filename.lower()
    try:
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(file_bytes))
            return df, errors
        if lower.endswith(".geojson") or lower.endswith(".json"):
            gdf = gpd.read_file(io.BytesIO(file_bytes))
            if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
                gdf = gdf.to_crs("EPSG:4326")
            if not gdf.geometry.geom_type.eq("Point").all() or gdf.geometry.is_empty.any():
                return None, ["GeoJSON geometrilerinin tamamı dolu Point olmalıdır."]
            gdf["latitude"] = gdf.geometry.y
            gdf["longitude"] = gdf.geometry.x
            return pd.DataFrame(gdf.drop(columns=["geometry"])), errors
        errors.append(f"Desteklenmeyen dosya formatı: '{filename}'. Yalnızca .csv veya .geojson yükleyiniz.")
        return None, errors
    except Exception as exc:
        errors.append(f"Dosya okunamadı ({type(exc).__name__}). Dosya biçimini ve şablonu kontrol edin.")
        return None, errors


def validate_and_enrich_upload(
    df: pd.DataFrame,
    gis_engine: LocalGISEngine,
    feature_columns: List[str],
) -> Tuple[pd.DataFrame | None, List[str], List[str]]:
    """5 aşamalı sütun, değer ve koordinat doğrulaması + eksik yerel öznitelik tamamlama."""
    errors: List[str] = []
    warnings: List[str] = []

    if df is None or len(df) == 0:
        return None, ["Yüklenen dosya boş (0 satır)."], warnings

    # 1. Zorunlu sütunlar
    missing_cols = [c for c in REQUIRED_UPLOAD_COLS if c not in df.columns]
    if missing_cols:
        errors.append(f"Eksik zorunlu sütunlar: {', '.join(missing_cols)}")

    has_price = "fiyat_tl" in df.columns or "unit_tl_m2" in df.columns
    if not has_price:
        errors.append("Fiyat bilgisi eksik: 'fiyat_tl' veya 'unit_tl_m2' sütunlarından en az biri bulunmalıdır.")

    if errors:
        return None, errors, warnings

    allowed = LISTING_FIELDS | set(RASTER_FILES) | set(OSM_LAYERS)
    unknown = set(df) - allowed
    if unknown:
        return None, ["Şablon dışı sütun mevcut. Yalnızca ilan şablonu ve belgelenen öznitelikleri yükleyin."], warnings
    clean = df.copy()
    for col, allowed in LISTING_CATEGORIES.items():
        if col in clean:
            values = clean[col].dropna().astype(str).str.strip()
            if not values.isin(allowed).all():
                errors.append(f"'{col}' sütunu için şablon kategorilerinden birini seçin.")
            clean.loc[values.index, col] = values
    if clean["imar_durumu"].isna().any() or clean["imar_durumu"].astype(str).str.strip().eq("").any():
        errors.append("'imar_durumu' boş bırakılamaz.")
    if "ilan_tarihi" in clean:
        parsed_dates = pd.to_datetime(clean["ilan_tarihi"], errors="coerce", format="mixed")
        if (clean["ilan_tarihi"].notna() & parsed_dates.isna()).any():
            errors.append("'ilan_tarihi' sütununda geçersiz tarih var.")
        clean["ilan_tarihi"] = parsed_dates.dt.strftime("%Y-%m-%d")

    # 2. Sayısal doğrulama
    for col in ["m2", "latitude", "longitude"]:
        clean[col] = pd.to_numeric(clean[col], errors="coerce")
        bad_rows = clean.index[~np.isfinite(clean[col])].tolist()
        if bad_rows:
            errors.append(f"'{col}' sütununda geçersiz/boş sayısal değer var (Satırlar: {[r + 2 for r in bad_rows[:10]]}).")

    if "fiyat_tl" in clean.columns:
        clean["fiyat_tl"] = pd.to_numeric(clean["fiyat_tl"], errors="coerce")
        if not np.isfinite(clean["fiyat_tl"]).all() or (clean["fiyat_tl"] <= 0).any():
            errors.append("'fiyat_tl' sütununda 0 veya geçersiz değerler var.")
        elif "unit_tl_m2" not in clean:
            clean["unit_tl_m2"] = (clean["fiyat_tl"] / clean["m2"]).round(2)
    if "unit_tl_m2" in clean:
        clean["unit_tl_m2"] = pd.to_numeric(clean["unit_tl_m2"], errors="coerce")
        if not np.isfinite(clean["unit_tl_m2"]).all() or (clean["unit_tl_m2"] <= 0).any():
            errors.append("'unit_tl_m2' (etiket) pozitif sayısal değer olmalıdır.")
        if "fiyat_tl" in clean and not np.isclose(clean["unit_tl_m2"], clean["fiyat_tl"] / clean["m2"], atol=0.01).all():
            errors.append("'unit_tl_m2' ile 'fiyat_tl / m2' eşleşmiyor.")
    for col in {"kaks_emsal", "gabari", *RASTER_FILES, *OSM_LAYERS} & set(clean):
        numeric = pd.to_numeric(clean[col], errors="coerce")
        if (clean[col].notna() & ~np.isfinite(numeric)).any():
            errors.append(f"'{col}' sütununda geçersiz sayısal değer var.")
        clean[col] = numeric

    if (clean["m2"] <= 0).any():
        bad_m2 = clean.index[clean["m2"] <= 0].tolist()
        errors.append(f"'m2' değeri 0'dan büyük olmalıdır (Satırlar: {[r + 2 for r in bad_m2[:10]]}).")

    # 3. Koordinat aralığı ve çalışma alanı sınırı doğrulaması
    bad_lat = clean.index[~clean["latitude"].between(-90, 90)].tolist()
    bad_lon = clean.index[~clean["longitude"].between(-180, 180)].tolist()
    if bad_lat or bad_lon:
        errors.append(f"Geçersiz enlem/boylam aralığı tespit edildi (Satırlar: {[r + 2 for r in (bad_lat + bad_lon)[:10]]}).")

    if errors:
        return None, errors, warnings

    if gis_engine.boundary_union_wgs84 is None:
        return None, ["Çalışma alanı sınır katmanı eksik."], warnings
    outside_rows = []
    for idx, row in clean.iterrows():
        if not gis_engine.is_inside_study_area(float(row["latitude"]), float(row["longitude"])):
            outside_rows.append(idx + 2)
    if outside_rows:
        errors.append(
            f"{len(outside_rows)} kayıt çalışma alanı (ilçe) sınırlarının DIŞINA düşüyor! "
            f"(Satır numaraları: {outside_rows[:10]}). Lütfen koordinatları kontrol edin."
        )
        return None, errors, warnings

    # 4. Eksik öznitelikleri yerel raster ve OSM katmanlarından otomatik hesapla
    extracted_rows = []
    for _, row in clean.iterrows():
        local_feats = gis_engine.extract_point_features(float(row["latitude"]), float(row["longitude"]))
        merged = row.to_dict()
        for k, v in local_feats.items():
            if k not in merged or pd.isna(merged.get(k)):
                merged[k] = v
        if "fiyat_tl" not in merged or pd.isna(merged.get("fiyat_tl")):
            merged["fiyat_tl"] = round(float(merged["unit_tl_m2"]) * float(merged["m2"]), 0)
        extracted_rows.append(merged)

    enriched = pd.DataFrame(extracted_rows)

    missing_model_feats = [c for c in feature_columns if c not in enriched.columns]
    if missing_model_feats:
        for c in missing_model_feats:
            enriched[c] = np.nan
        warnings.append(f"Eksik kalan öznitelikler varsayılan medyan/mod ile tamamlanacak: {', '.join(missing_model_feats)}")

    return enriched, errors, warnings


def retrain_active_model(
    baseline: pd.DataFrame,
    current: pd.DataFrame,
    new_data: pd.DataFrame,
    model,
    registry: dict,
    grid: pd.DataFrame,
    random_state: int = 42,
    n_splits: int = 5,
) -> dict:
    """Karşılaştırmayı ortak bloklarda yapar ve yeni oturum durumunu döndürür."""
    coordinates = ["x", "y"]
    features = registry["feature_columns"]
    previous = registry["history"][-1]
    additions = new_data.copy()
    additions["ilan_no"] = [f"YENI_{i:04d}" for i in range(len(current) + 1, len(current) + len(additions) + 1)]
    combined = pd.concat([current, additions.reindex(columns=baseline.columns)], ignore_index=True)
    if combined.duplicated(coordinates).any():
        raise ValueError("Aynı parsel koordinatı tekrar yüklenemez.")
    n_splits = min(n_splits, baseline[coordinates].drop_duplicates().shape[0])
    if n_splits < 2:
        raise ValueError("Mekânsal değerlendirme için en az iki farklı konum gerekli.")

    blocks = KMeans(n_clusters=n_splits, random_state=random_state, n_init=10).fit(baseline[coordinates])
    anchor_groups = blocks.labels_
    current_groups = blocks.predict(current[coordinates])
    combined_groups = blocks.predict(combined[coordinates])
    y = baseline["unit_tl_m2"]
    before = np.zeros(len(baseline))
    after = np.zeros(len(baseline))
    for _, test in GroupKFold(n_splits=n_splits).split(baseline, y, anchor_groups):
        held_out = anchor_groups[test]
        test_input = baseline.iloc[test][features]
        for frame, groups, predictions in ((current, current_groups, before), (combined, combined_groups, after)):
            train = frame[~np.isin(groups, held_out)]
            fitted = clone(model).fit(train[features], train["unit_tl_m2"])
            predictions[test] = np.maximum(fitted.predict(test_input), 0)

    updated_model = clone(model).fit(combined[features], combined["unit_tl_m2"])
    chunk_size = 50_000
    n_grid = len(grid)
    values = np.empty(n_grid, dtype=np.float32)
    for start in range(0, n_grid, chunk_size):
        stop = min(start + chunk_size, n_grid)
        batch_preds = np.maximum(updated_model.predict(grid.iloc[start:stop][features]), 0.0)
        values[start:stop] = batch_preds.astype(np.float32)
    median = float(np.median(values))
    if not np.isfinite(values).all() or median <= 0:
        raise ValueError("Yeni model geçerli bir ilçe medyanı üretmedi.")
    new_grid = grid.copy(deep=False)
    new_grid["predicted_tl_m2"] = values
    new_grid["price_index"] = (values / median * 100.0).astype(np.float32)
    comparable_previous = {
        **previous,
        "r2_spatial_cv": round(float(r2_score(y, before)), 4),
        "rmse_tl_m2": round(float(root_mean_squared_error(y, before)), 2),
    }
    entry = {
        "version": f"v1.{len(registry['history'])}",
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model_name": previous["model_name"],
        "n_samples": len(combined),
        "r2_spatial_cv": round(float(r2_score(y, after)), 4),
        "rmse_tl_m2": round(float(root_mean_squared_error(y, after)), 2),
    }
    return {
        "model": updated_model, "data": combined, "grid": new_grid,
        "registry": {**registry, "active_version": entry["version"], "history": [*registry["history"], entry]},
        "comparison": [comparable_previous, entry],
    }
