"""
Senaryo Analizi ("What-If" Simülasyon) Motoru.

Desteklenen senaryolar:
  1. İmar / Emsal Değişikliği: Seçilen emsal (kaks_emsal) ve/veya imar durumu
     değiştirildiğinde değerlerdeki (TL/m² ve %) değişimi hesaplar.
  2. Yeni Altyapı Yatırımı (Yeni Metro/Toplu Taşıma İstasyonu veya Yeni Park Ekleme):
     Haritada tıklanan yeni tesisin UTM koordinatına göre tüm ızgara hücrelerinin
     veya ilanların yeni uzaklığını yerel olarak hesaplar (min(eski_uzaklik, yeni_uzaklik))
     ve tahmin edilen değerlerdeki mekânsal değişimi (Δ TL/m² ve % artış) döndürür.
"""

from __future__ import annotations

from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd


def run_zoning_far_scenario(
    model,
    feature_columns: List[str],
    base_df: pd.DataFrame,
    new_emsal: float,
    new_imar: str | None = None,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    df_sc = base_df.copy()
    base_preds = np.clip(model.predict(df_sc[feature_columns]), a_min=0.0, a_max=None)

    if "kaks_emsal" in df_sc.columns:
        df_sc["kaks_emsal"] = float(new_emsal)
    if new_imar and "imar_durumu" in df_sc.columns:
        df_sc["imar_durumu"] = new_imar

    new_preds = np.clip(model.predict(df_sc[feature_columns]), a_min=0.0, a_max=None)
    delta = new_preds - base_preds
    pct = np.where(base_preds > 0, (delta / base_preds) * 100.0, 0.0)

    out = base_df[["latitude", "longitude", "x", "y"]].copy()
    out["base_tl_m2"] = np.round(base_preds, 2)
    out["scenario_tl_m2"] = np.round(new_preds, 2)
    out["delta_tl_m2"] = np.round(delta, 2)
    out["delta_pct"] = np.round(pct, 2)

    summary = {
        "mean_base_tl_m2": round(float(np.mean(base_preds)), 2),
        "mean_new_tl_m2": round(float(np.mean(new_preds)), 2),
        "mean_delta_tl_m2": round(float(np.mean(delta)), 2),
        "mean_delta_pct": round(float(np.mean(pct)), 2),
        "max_delta_tl_m2": round(float(np.max(delta)), 2),
        "affected_count": int(np.sum(np.abs(delta) > 1.0)),
    }
    return out, summary


def run_new_facility_scenario(
    model,
    feature_columns: List[str],
    base_df: pd.DataFrame,
    facility_type: str,
    facility_x: float,
    facility_y: float,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """
    facility_type: 'transit' (Yeni Metro/Durak) -> 'dist_transit'
                   'park'    (Yeni Park)        -> 'dist_park'
    """
    target_dist_col = "dist_transit" if facility_type == "transit" else "dist_park"
    df_sc = base_df.copy()

    base_preds = np.clip(model.predict(df_sc[feature_columns]), a_min=0.0, a_max=None)

    if target_dist_col in df_sc.columns:
        dx = df_sc["x"].to_numpy(dtype=float) - float(facility_x)
        dy = df_sc["y"].to_numpy(dtype=float) - float(facility_y)
        dist_to_new = np.hypot(dx, dy)
        df_sc[target_dist_col] = np.minimum(df_sc[target_dist_col].to_numpy(dtype=float), dist_to_new)

    new_preds = np.clip(model.predict(df_sc[feature_columns]), a_min=0.0, a_max=None)
    delta = new_preds - base_preds
    pct = np.where(base_preds > 0, (delta / base_preds) * 100.0, 0.0)

    out = base_df[["latitude", "longitude", "x", "y"]].copy()
    out["base_tl_m2"] = np.round(base_preds, 2)
    out["scenario_tl_m2"] = np.round(new_preds, 2)
    out["delta_tl_m2"] = np.round(delta, 2)
    out["delta_pct"] = np.round(pct, 2)

    summary = {
        "target_feature": target_dist_col,
        "mean_base_tl_m2": round(float(np.mean(base_preds)), 2),
        "mean_new_tl_m2": round(float(np.mean(new_preds)), 2),
        "mean_delta_tl_m2": round(float(np.mean(delta)), 2),
        "mean_delta_pct": round(float(np.mean(pct)), 2),
        "max_delta_tl_m2": round(float(np.max(delta)), 2),
        "affected_count": int(np.sum(np.abs(delta) > 1.0)),
    }
    return out, summary
