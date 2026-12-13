"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Otomatik Doğrulama Test Paketi.
Web CBS arka uç motorunun (değerleme, ±%15 makul fiyat, senaryo analizi,
CSV/GeoJSON doğrulama ve çevrimdışı çalışma) hatasız çalıştığını test eder.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import box

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from modules.valuation import assign_value_classes, evaluate_fair_price, search_best_value_listings
from modules.scenarios import run_new_facility_scenario, run_zoning_far_scenario
from modules.upload_retrain import parse_uploaded_file, validate_and_enrich_upload
from modules.local_gis import LocalGISEngine


class _DummyModel:
    """Basit doğrusal sentetik test modeli (emsal artışı + parka yakınlık fiyatı artırır)."""
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        emsal = X["kaks_emsal"].fillna(0.3).to_numpy(dtype=float)
        d_park = X["dist_park"].fillna(1000.0).to_numpy(dtype=float)
        return 3000.0 + emsal * 2000.0 + np.maximum(0.0, 2000.0 - d_park) * 0.5


def run_all_tests() -> None:
    # 1. ±%15 Makul Fiyat Kontrolü Testi
    r_cheap = evaluate_fair_price(asking_total_tl=1_500_000, area_m2=500, predicted_tl_m2=5000, tolerance_pct=15.0)
    assert r_cheap["label"] == "Ucuz", f"Beklenen Ucuz, gelen: {r_cheap}"

    r_fair = evaluate_fair_price(asking_total_tl=2_600_000, area_m2=500, predicted_tl_m2=5000, tolerance_pct=15.0)
    assert r_fair["label"] == "Makul", f"Beklenen Makul, gelen: {r_fair}"

    r_exp = evaluate_fair_price(asking_total_tl=3_500_000, area_m2=500, predicted_tl_m2=5000, tolerance_pct=15.0)
    assert r_exp["label"] == "Pahalı", f"Beklenen Pahalı, gelen: {r_exp}"
    print("[PASS] 1. ±%15 Makul fiyat kontrolü (Ucuz / Makul / Pahalı)")

    # 2. Bütçe / Alan / İmar Araması & Değer Sınıfları Testi
    sample_df = pd.DataFrame({
        "ilan_no": [f"PARSEL_{i:04d}" for i in range(1, 11)],
        "imar_durumu": ["Konut"] * 6 + ["Ticari"] * 4,
        "m2": [300, 500, 600, 450, 800, 1000, 350, 400, 700, 900],
        "fiyat_tl": [1.5e6, 2.0e6, 3.0e6, 2.2e6, 4.0e6, 5.0e6, 2.5e6, 3.2e6, 6.0e6, 8.0e6],
        "unit_tl_m2": [5000, 4000, 5000, 4888, 5000, 5000, 7142, 8000, 8571, 8888],
        "diff_pct": [-25.0, -18.0, 2.0, -5.0, 10.0, 22.0, -12.0, 5.0, 18.0, 30.0],
    })
    cls = assign_value_classes(sample_df["unit_tl_m2"])
    assert len(cls) == 10
    best = search_best_value_listings(sample_df, max_budget_tl=3_000_000, min_m2=300, max_m2=600, selected_zoning=["Konut"])
    assert best.iloc[0]["ilan_no"] == "PARSEL_0001", "En avantajlı (en düşük diff_pct) ilan ilk sırada olmalı!"
    print("[PASS] 2. Bütçe/Alan/İmar fırsat araması ve 5 sınıflı değer kategorileri")

    # 3. Senaryo Motoru Testi (Emsal + Yeni Park Ekleme)
    sc_df = pd.DataFrame({
        "latitude": [41.25, 41.26],
        "longitude": [32.69, 32.70],
        "x": [474000.0, 475000.0],
        "y": [4566000.0, 4567000.0],
        "imar_durumu": ["Konut", "Konut"],
        "kaks_emsal": [0.30, 0.30],
        "dist_park": [1800.0, 1900.0],
        "dist_transit": [1500.0, 1600.0],
    })
    dummy = _DummyModel()
    feat_cols = ["imar_durumu", "kaks_emsal", "dist_park", "dist_transit"]

    _, summ_far = run_zoning_far_scenario(dummy, feat_cols, sc_df, new_emsal=1.20)
    assert summ_far["mean_delta_tl_m2"] > 0, "Emsal artışı değer artışı üretmeli!"

    _, summ_park = run_new_facility_scenario(dummy, feat_cols, sc_df, "park", 474050.0, 4566050.0)
    assert summ_park["mean_delta_tl_m2"] > 0, "Yeni park eklenmesi yakın parsellerde değer artışı üretmeli!"
    print("[PASS] 3. Senaryo analizi (Emsal değişikliği & yeni park/metro ekleme)")

    # 4. CSV / GeoJSON Yükleme Doğrulaması Testi
    gis = LocalGISEngine(ROOT)
    gis.boundary_union_wgs84 = box(32.50, 41.10, 32.90, 41.40)
    gis.water_union_wgs84 = None
    bad_csv = b"imar_durumu,m2,fiyat_tl,latitude,longitude\nKonut,-100,1000000,41.25,32.69\n"
    df_bad, errs_parse = parse_uploaded_file(bad_csv, "test.csv")
    assert not errs_parse
    _, val_errs, _ = validate_and_enrich_upload(df_bad, gis, feat_cols)
    assert len(val_errs) > 0, "Negatif m2 doğrulama hatası vermeli!"

    good_csv = (ROOT / "templates" / "yeni_ilan_sablonu.csv").read_bytes()
    df_good, errs_p2 = parse_uploaded_file(good_csv, "yeni_ilan_sablonu.csv")
    assert not errs_p2
    enriched, val_errs2, _ = validate_and_enrich_upload(df_good, gis, feat_cols)
    assert not val_errs2 and len(enriched) == 2
    geojson = ROOT / "templates" / "yeni_ilan_sablonu.geojson"
    frame, parse_errors = parse_uploaded_file(geojson.read_bytes(), geojson.name)
    assert not parse_errors
    _, geojson_errors, _ = validate_and_enrich_upload(frame, gis, feat_cols)
    assert not geojson_errors
    _, leak_errors, _ = validate_and_enrich_upload(df_good.assign(gercek_ilan_no="TEST"), gis, feat_cols)
    assert leak_errors
    _, outside_errors, _ = validate_and_enrich_upload(df_good.assign(latitude=10), gis, feat_cols)
    assert outside_errors
    print("[PASS] 4. CSV/GeoJSON, özel sütun ve alan dışı koordinat doğrulaması")

    print("\nTÜM OTOMATİK TESTLER BAŞARIYLA GEÇTİ!")


if __name__ == "__main__":
    run_all_tests()
