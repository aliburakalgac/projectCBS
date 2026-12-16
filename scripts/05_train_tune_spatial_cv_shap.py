"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 4
Makine Öğrenmesi Modelleri (Random Forest, XGBoost, LightGBM),
Hiperparametre Ayarlama, Mekânsal (Blok) Çapraz Doğrulama (R² ve RMSE) ve SHAP Analizi.

Girdi:
  - data/processed/regression_dataset.csv

Çıktılar:
  - models/model_comparison.csv & models/model_comparison.md
  - models/best_model_v1.joblib & models/active_model.joblib
  - models/model_registry.json
  - outputs/maps/03_mekansal_cv_bloklari.png
  - outputs/figures/shap_beeswarm.png & outputs/figures/shap_importance_bar.png
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple

import joblib
import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


FORBIDDEN_INPUT_COLS = {
    "ilan_no", "gercek_ilan_no", "url", "ilan_tarihi", "toplama_tarihi",
    "fiyat_tl", "unit_tl_m2", "latitude", "longitude", "x", "y", "geometry",
}


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_preprocessor(X: pd.DataFrame):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder

    cat_cols = [col for col in ("imar_durumu", "tapu_durumu", "kimden", "land_cover") if col in X]
    num_cols = [c for c in X.columns if c not in cat_cols]

    num_pipe = Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True))])
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer([("num", num_pipe, num_cols), ("cat", cat_pipe, cat_cols)]), num_cols, cat_cols


def evaluate_spatial_cv(estimator, X: pd.DataFrame, y: np.ndarray, groups: np.ndarray, n_splits: int) -> Tuple[float, float, float]:
    from sklearn.base import clone
    from sklearn.model_selection import GroupKFold
    from sklearn.metrics import r2_score, root_mean_squared_error, mean_absolute_error

    gkf = GroupKFold(n_splits=n_splits)
    preds = np.zeros(len(y), dtype=float)
    for train_idx, test_idx in gkf.split(X, y, groups):
        fold = clone(estimator)
        if hasattr(fold, "param_distributions"):
            fold.fit(X.iloc[train_idx], y[train_idx], groups=groups[train_idx])
        else:
            fold.fit(X.iloc[train_idx], y[train_idx])
        preds[test_idx] = np.maximum(fold.predict(X.iloc[test_idx]), 0)

    r2 = float(r2_score(y, preds))
    rmse = float(root_mean_squared_error(y, preds))
    mae = float(mean_absolute_error(y, preds))
    return r2, rmse, mae


def run_training_pipeline(root: Path) -> None:
    import matplotlib.pyplot as plt
    import shap
    from sklearn.cluster import KMeans
    from sklearn.compose import TransformedTargetRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.model_selection import GroupKFold, RandomizedSearchCV
    from sklearn.pipeline import Pipeline
    from xgboost import XGBRegressor
    from lightgbm import LGBMRegressor

    cfg = load_config(root)
    rs = int(cfg["modeling"]["random_state"])
    n_splits = int(cfg["modeling"]["spatial_cv_folds"])
    target_col = cfg["modeling"]["target_column"]

    csv_path = root / "data" / "processed" / "regression_dataset.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Önce scripts/03_extract_all_features.py çalıştırılmalı: {csv_path}")

    df = pd.read_csv(csv_path)
    y = df[target_col].to_numpy(dtype=float)

    from app.modules.local_gis import OSM_LAYERS, RASTER_FILES
    allowed = {"imar_durumu", "m2", "kaks_emsal", "gabari", "tapu_durumu", "kimden", *OSM_LAYERS, *RASTER_FILES}
    feature_cols = [c for c in df.columns if c in allowed and df[c].notna().any()]
    if len(feature_cols) < 15 or not np.isfinite(y).all() or (y <= 0).any():
        raise ValueError("Model için en az 15 kullanılabilir öznitelik ve sonlu, pozitif fiyatlar gerekli.")
    assert "fiyat_tl" not in feature_cols and target_col not in feature_cols, "Hedef sızıntısı (Target Leakage) engellendi!"

    X = df[feature_cols].copy()
    print(f"[1/5] Eğitim verisi yüklendi: N={len(df)}, Öznitelik Sayısı={len(feature_cols)}")

    # Mekânsal Bloklar (Spatial Block CV)
    coords = df[["x", "y"]].to_numpy(dtype=float)
    kmeans = KMeans(n_clusters=n_splits, random_state=rs, n_init=10)
    spatial_blocks = kmeans.fit_predict(coords)
    if len(np.unique(spatial_blocks)) != n_splits or n_splits < 3:
        raise ValueError("İç/dış mekânsal CV için en az üç dolu blok gerekli.")

    # Mekânsal CV Blok Haritası
    map_dir = root / "outputs" / "maps"
    fig_dir = root / "outputs" / "figures"
    model_dir = root / "models"
    for d in (map_dir, fig_dir, model_dir):
        d.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(8.5, 6.5), dpi=300)
    sc = ax.scatter(coords[:, 0], coords[:, 1], c=spatial_blocks, cmap="tab10", s=38, edgecolors="black", linewidth=0.35)
    ax.set_title(f"Mekânsal (Blok) Çapraz Doğrulama Kümeleri (K={n_splits})", fontsize=11, fontweight="bold")
    ax.set_xlabel("Doğu / Easting (m)")
    ax.set_ylabel("Kuzey / Northing (m)")
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.colorbar(sc, ax=ax, label="Mekânsal Blok ID")
    plt.tight_layout()
    plt.savefig(map_dir / "03_mekansal_cv_bloklari.png", dpi=300)
    plt.close(fig)

    preprocessor, num_cols, cat_cols = build_preprocessor(X)

    def wrap_model(reg, log_target=True):
        from sklearn.base import clone

        pipe = Pipeline([("prep", clone(preprocessor)), ("reg", clone(reg))])
        if log_target:
            return TransformedTargetRegressor(regressor=pipe, func=np.log1p, inverse_func=np.expm1)
        return TransformedTargetRegressor(regressor=pipe)

    base_models = {
        "Random Forest": RandomForestRegressor(random_state=rs, n_jobs=2),
        "XGBoost": XGBRegressor(random_state=rs, n_jobs=2, verbosity=0),
        "LightGBM": LGBMRegressor(random_state=rs, n_jobs=2, verbose=-1, subsample_freq=1),
    }

    param_grids = {
        "Random Forest": {
            "regressor__reg__n_estimators": [120, 220, 350],
            "regressor__reg__max_depth": [None, 8, 14, 20],
            "regressor__reg__min_samples_leaf": [1, 2, 4, 6],
            "regressor__reg__max_features": ["sqrt", 0.6, 0.8, 1.0],
        },
        "XGBoost": {
            "regressor__reg__n_estimators": [120, 220, 350],
            "regressor__reg__learning_rate": [0.03, 0.06, 0.1],
            "regressor__reg__max_depth": [3, 5, 7],
            "regressor__reg__subsample": [0.7, 0.85, 1.0],
            "regressor__reg__colsample_bytree": [0.7, 0.85, 1.0],
        },
        "LightGBM": {
            "regressor__reg__n_estimators": [120, 220, 350],
            "regressor__reg__learning_rate": [0.03, 0.06, 0.1],
            "regressor__reg__num_leaves": [15, 31, 63],
            "regressor__reg__min_child_samples": [5, 10, 20],
            "regressor__reg__subsample": [0.7, 0.85, 1.0],
        },
    }

    results: List[Dict[str, Any]] = []
    fitted_candidates: Dict[str, Any] = {}

    print("[2/5] 3 ML Modeli (Varsayılan ve Hiperparametre Ayarlı) Mekânsal Blok CV ile değerlendiriliyor...")
    inner_cv = GroupKFold(n_splits=n_splits - 1)
    for name, reg in base_models.items():
        for target_name, log_target in (("Doğrudan", False), ("log1p", True)):
            default_est = wrap_model(reg, log_target)
            search = RandomizedSearchCV(
                estimator=default_est,
                param_distributions=param_grids[name],
                n_iter=int(cfg["modeling"].get("search_iterations", 8)),
                scoring="neg_root_mean_squared_error",
                cv=inner_cv,
                random_state=rs,
                n_jobs=1,
                error_score="raise",
            )
            for label, candidate in (("Varsayılan", default_est), ("Ayarlanmış", search)):
                r2, rmse, mae = evaluate_spatial_cv(candidate, X, y, spatial_blocks, n_splits)
                results.append({
                    "Model": name, "Ayarlama": label, "Hedef": target_name,
                    "R2_SpatialCV": round(r2, 4), "RMSE_TL_m2": round(rmse, 2),
                    "MAE_TL_m2": round(mae, 2),
                })
                fitted_candidates[(name, label, target_name)] = candidate
                print(f"    {name} | {label} | {target_name}: R²={r2:.4f}, RMSE={rmse:,.2f}")

    comp_df = pd.DataFrame(results).sort_values("RMSE_TL_m2", ascending=True).reset_index(drop=True)
    comp_df.to_csv(model_dir / "model_comparison.csv", index=False, encoding="utf-8-sig")
    md_header = "| " + " | ".join(comp_df.columns) + " |"
    md_sep = "| " + " | ".join(["---"] * len(comp_df.columns)) + " |"
    md_rows = ["| " + " | ".join(str(v) for v in row) + " |" for row in comp_df.itertuples(index=False)]
    (model_dir / "model_comparison.md").write_text("\n".join([md_header, md_sep] + md_rows) + "\n", encoding="utf-8")
    print(f"[3/5] Model karşılaştırma tablosu kaydedildi:\n{comp_df.to_string(index=False)}")

    # En iyi modeli tüm veri üzerinde eğit ve kaydet
    best_row = comp_df.iloc[0]
    winner = (best_row["Model"], best_row["Ayarlama"], best_row["Hedef"])
    best_key = " / ".join(winner)
    best_model = fitted_candidates[winner]
    if isinstance(best_model, RandomizedSearchCV):
        best_model.fit(X, y, groups=spatial_blocks)
        best_model = best_model.best_estimator_
    else:
        best_model.fit(X, y)

    joblib.dump(best_model, model_dir / "best_model_v1.joblib")
    joblib.dump(best_model, model_dir / "active_model.joblib")

    registry = {
        "active_version": "v1.0",
        "feature_columns": feature_cols,
        "numeric_columns": num_cols,
        "categorical_columns": cat_cols,
        "history": [
            {
                "version": "v1.0",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "model_name": best_key,
                "n_samples": int(len(df)),
                "r2_spatial_cv": float(best_row["R2_SpatialCV"]),
                "rmse_tl_m2": float(best_row["RMSE_TL_m2"]),
                "mae_tl_m2": float(best_row["MAE_TL_m2"]),
            }
        ],
    }
    with open(model_dir / "model_registry.json", "w", encoding="utf-8") as f:
        json.dump(registry, f, ensure_ascii=False, indent=2)
    print(f"[4/5] En iyi model ({best_key}) kaydedildi: {model_dir / 'best_model_v1.joblib'}")

    # SHAP Analizi (En iyi ağaç modeli üzerinde - XGBoost yerel C++ TreeSHAP dahil 0.1 sn!)
    print("[5/5] SHAP açıklanabilirlik grafikleri üretiliyor...")
    inner_pipe = best_model.regressor_
    prep_fitted = inner_pipe.named_steps["prep"]
    reg_fitted = inner_pipe.named_steps["reg"]
    X_trans = np.asarray(prep_fitted.transform(X), dtype=float)
    feat_names = prep_fitted.get_feature_names_out()
    feat_names_clean = [f.replace("num__", "").replace("cat__", "") for f in feat_names]

    if isinstance(reg_fitted, XGBRegressor):
        import xgboost as xgb
        contribs = reg_fitted.get_booster().predict(xgb.DMatrix(X_trans), pred_contribs=True)
        shap_values = contribs[:, :-1]
        base_val = float(np.mean(contribs[:, -1]))
    else:
        explainer = shap.TreeExplainer(reg_fitted)
        sv_exp = explainer(X_trans)
        shap_values = sv_exp.values
        if shap_values.ndim == 3:
            shap_values = shap_values[:, :, 0]
        base_val = float(np.mean(sv_exp.base_values)) if hasattr(sv_exp, "base_values") else 0.0

    # 1) Beeswarm Summary Plot
    plt.figure(figsize=(9, 6.5))
    shap.summary_plot(shap_values, X_trans, feature_names=feat_names_clean, show=False, max_display=15)
    plt.title(f"SHAP Öznitelik Etki Dağılımı — {best_key}", fontsize=11, fontweight="bold")
    plt.tight_layout()
    plt.savefig(fig_dir / "shap_beeswarm.png", dpi=300, bbox_inches="tight")
    plt.close()

    # 2) Global Importance Bar Plot
    plt.figure(figsize=(9, 6))
    shap.summary_plot(shap_values, X_trans, feature_names=feat_names_clean, plot_type="bar", show=False, max_display=15)
    plt.title(f"SHAP Ortalama Mutlak Önem Sırası — {best_key}", fontsize=11, fontweight="bold")
    plt.tight_layout()
    plt.savefig(fig_dir / "shap_importance_bar.png", dpi=300, bbox_inches="tight")
    plt.close()

    # 3) En Önemli 3 Öznitelik İçin SHAP Dependence Plots
    mean_abs = np.abs(shap_values).mean(axis=0)
    pd.DataFrame({"feature": feat_names_clean, "mean_abs_shap": mean_abs}).sort_values(
        "mean_abs_shap", ascending=False
    ).to_csv(fig_dir / "shap_importance.csv", index=False)
    top3_idx = np.argsort(mean_abs)[::-1][: min(3, len(feat_names_clean))]
    fig_dep, axes = plt.subplots(1, len(top3_idx), figsize=(5.2 * len(top3_idx), 4.5), dpi=300)
    if len(top3_idx) == 1:
        axes = [axes]
    for ax_i, f_idx in zip(axes, top3_idx):
        ax_i.scatter(X_trans[:, f_idx], shap_values[:, f_idx], c="#1565C0", alpha=0.65, s=22, edgecolors="white", linewidth=0.3)
        ax_i.axhline(0, color="gray", linestyle="--", linewidth=0.9)
        ax_i.set_xlabel(feat_names_clean[f_idx])
        ax_i.set_ylabel("SHAP Etkisi (log1p)" if winner[2] == "log1p" else "SHAP Etkisi (TL/m²)")
        ax_i.set_title(f"SHAP Bağımlılık: {feat_names_clean[f_idx]}", fontsize=10, fontweight="bold")
        ax_i.grid(True, linestyle=":", alpha=0.4)
    plt.tight_layout()
    plt.savefig(fig_dir / "shap_dependence_top3.png", dpi=300, bbox_inches="tight")
    plt.close(fig_dep)

    # 4) Örnek Parsel SHAP Waterfall Grafiği
    sample_idx = int(np.argmax(y))
    exp_single = shap.Explanation(
        values=shap_values[sample_idx],
        base_values=base_val,
        data=X_trans[sample_idx],
        feature_names=feat_names_clean,
    )
    plt.figure(figsize=(11.0, 6.4))
    shap.plots.waterfall(exp_single, max_display=12, show=False)
    fig_wf = plt.gcf()
    lo, hi = fig_wf.axes[0].get_xlim()
    span = max(hi - lo, 1.0)
    new_xlim = (lo - span * 0.24, hi + span * 0.06)
    for ax_wf in fig_wf.axes:
        ax_wf.set_xlim(new_xlim)
    fig_wf.suptitle(f"Örnek Parsel SHAP Şelale (Waterfall) Açıklaması ({df.iloc[sample_idx]['ilan_no']})", fontsize=11, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig(fig_dir / "shap_waterfall_sample.png", dpi=300, bbox_inches="tight")
    plt.close(fig_wf)

    print(f"[OK] Tüm SHAP grafikleri kaydedildi: {fig_dir}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    run_training_pipeline(project_root)
