"""
Değerleme Motoru: Tahmin, ±%15 Makul Fiyat Kontrolü, Bütçe/Alan/İmar Araması
ve 5 Sınıflı Değer Kategorilendirmesi.
"""

from __future__ import annotations

from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd


VALUE_CLASS_LABELS = ["Çok Düşük", "Düşük", "Orta", "Yüksek", "Çok Yüksek"]


def predict_single(model, feature_columns: List[str], feature_row: Dict[str, Any], median_tl_m2: float) -> Dict[str, float]:
    row_df = pd.DataFrame([{c: feature_row.get(c, np.nan) for c in feature_columns}])
    pred_m2 = float(np.clip(model.predict(row_df)[0], a_min=0.0, a_max=None))
    area_m2 = float(feature_row.get("m2", 500.0) or 500.0)
    price_idx = (pred_m2 / median_tl_m2) * 100.0 if median_tl_m2 > 0 else 100.0
    return {
        "predicted_tl_m2": round(pred_m2, 2),
        "predicted_total_tl": round(pred_m2 * area_m2, 0),
        "price_index": round(price_idx, 1),
    }


def evaluate_fair_price(asking_total_tl: float, area_m2: float, predicted_tl_m2: float, tolerance_pct: float = 15.0) -> Dict[str, Any]:
    """
    Alıcılar için makul fiyat kontrolü:
      - Fark < -%15  -> Ucuz (Fırsat)
      - -%15..+%15   -> Makul (Piyasa Değerinde)
      - Fark > +%15  -> Pahalı
    """
    asking_tl_m2 = asking_total_tl / area_m2 if area_m2 > 0 else 0.0
    predicted_total_tl = predicted_tl_m2 * area_m2
    diff_pct = ((asking_tl_m2 - predicted_tl_m2) / predicted_tl_m2) * 100.0 if predicted_tl_m2 > 0 else 0.0
    diff_total_tl = asking_total_tl - predicted_total_tl

    if diff_pct < -tolerance_pct:
        label = "Ucuz"
        color = "#2E7D32"
        badge = "🟢 UCUZ (Fırsat / Piyasa Altı)"
    elif diff_pct <= tolerance_pct:
        label = "Makul"
        color = "#F9A825"
        badge = "🟡 MAKUL (Piyasa Değerinde)"
    else:
        label = "Pahalı"
        color = "#C62828"
        badge = "🔴 PAHALI (Piyasa Üstü)"

    return {
        "asking_tl_m2": round(asking_tl_m2, 2),
        "predicted_tl_m2": round(predicted_tl_m2, 2),
        "predicted_total_tl": round(predicted_total_tl, 0),
        "diff_pct": round(diff_pct, 2),
        "diff_total_tl": round(diff_total_tl, 0),
        "label": label,
        "badge": badge,
        "color": color,
    }


def assign_value_classes(series: pd.Series) -> pd.Series:
    """Birim fiyatları 5 eşit yüzdelik dilime (Çok Düşük -> Çok Yüksek) ayırır."""
    ranked = series.rank(method="average", pct=True)
    if series.nunique() < 2:
        return pd.Series("Orta", index=series.index)
    return pd.cut(ranked, bins=[0, .2, .4, .6, .8, 1], labels=VALUE_CLASS_LABELS).astype(str)


def search_best_value_listings(
    df: pd.DataFrame,
    max_budget_tl: float,
    min_m2: float,
    max_m2: float,
    selected_zoning: List[str],
) -> pd.DataFrame:
    """Bütçe, alan ve imar durumuna göre filtreler ve fiyat avantajına göre sıralar."""
    sub = df.copy()
    if "fiyat_tl" in sub.columns:
        sub = sub[sub["fiyat_tl"] <= max_budget_tl]
    if "m2" in sub.columns:
        sub = sub[(sub["m2"] >= min_m2) & (sub["m2"] <= max_m2)]
    if selected_zoning and "imar_durumu" in sub.columns:
        sub = sub[sub["imar_durumu"].isin(selected_zoning)]

    if len(sub) > 0 and "diff_pct" in sub.columns:
        sub = sub.sort_values("diff_pct", ascending=True).reset_index(drop=True)
    return sub
