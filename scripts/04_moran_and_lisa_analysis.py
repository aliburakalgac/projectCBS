"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 3B
Mekânsal Özilişki (Spatial Autocorrelation): Global Moran's I ve LISA Küme Haritası.

Girdi:
  - data/processed/value_points.gpkg
  - (Varsa) data/vectors/study_area_boundary.gpkg

Çıktılar:
  - outputs/figures/moran_summary.json
  - outputs/figures/moran_scatterplot.png
  - outputs/maps/02_lisa_kume_haritasi.png
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any

import numpy as np
import yaml


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_spatial_autocorrelation(root: Path, points_path: Path | None = None) -> None:
    import geopandas as gpd
    import matplotlib.pyplot as plt
    from libpysal.weights import KNN, DistanceBand
    from esda.moran import Moran, Moran_Local

    cfg = load_config(root)
    crs_proj = cfg["study_area"]["crs_projected"]
    district = cfg["study_area"]["district"]
    province = cfg["study_area"]["province"]

    if points_path is None:
        points_path = root / "data" / "processed" / "value_points.gpkg"
    if not points_path.is_file():
        raise FileNotFoundError(f"Analiz için birim fiyatları içeren nokta katmanı gerekli: {points_path}")

    gdf = gpd.read_file(points_path).to_crs(crs_proj)
    y = gdf["unit_tl_m2"].to_numpy(dtype=float)
    if len(y) < 3 or not np.isfinite(y).all() or np.ptp(y) == 0 or (y <= 0).any():
        raise ValueError("Moran ve LISA için en az üç gözlem ve değişken, pozitif birim fiyatlar gerekli.")
    random_state = int(cfg["modeling"]["random_state"])
    np.random.seed(random_state)
    y_log = np.log1p(y)

    # Mekânsal ağırlık matrisi (KNN k=8, satır standartlaştırılmış)
    k = min(8, max(2, len(gdf) - 1))
    w = KNN.from_dataframe(gdf, k=k)
    w.transform = "R"

    # Global Moran's I (KNN ve Mesafe Bandı duyarlılık kontrolü)
    mi_raw = Moran(y, w, permutations=999)
    mi_log = Moran(y_log, w, permutations=999)

    dist_band_info = None
    try:
        from libpysal.weights import min_threshold_distance
        coords_arr = np.column_stack([gdf.geometry.x.to_numpy(), gdf.geometry.y.to_numpy()])
        thresh = max(float(min_threshold_distance(coords_arr)) * 1.05, 100.0)
        w_dist = DistanceBand.from_dataframe(gdf, threshold=thresh, silence_warnings=True)
        w_dist.transform = "R"
        mi_dist = Moran(y, w_dist, permutations=499)
        dist_band_info = {
            "threshold_m": round(thresh, 1),
            "morans_I": round(float(mi_dist.I), 4),
            "p_sim": round(float(mi_dist.p_sim), 4),
        }
    except Exception:
        pass

    summary = {
        "n_points": int(len(gdf)),
        "weights": f"KNN (k={k}, row-standardized)",
        "unit_tl_m2": {
            "morans_I": round(float(mi_raw.I), 4),
            "expected_I": round(float(mi_raw.EI), 4),
            "z_sim": round(float(mi_raw.z_sim), 4),
            "p_sim": round(float(mi_raw.p_sim), 4),
        },
        "log1p_unit_tl_m2": {
            "morans_I": round(float(mi_log.I), 4),
            "expected_I": round(float(mi_log.EI), 4),
            "z_sim": round(float(mi_log.z_sim), 4),
            "p_sim": round(float(mi_log.p_sim), 4),
        },
        "distance_band_sensitivity": dist_band_info,
    }

    fig_dir = root / "outputs" / "figures"
    map_dir = root / "outputs" / "maps"
    fig_dir.mkdir(parents=True, exist_ok=True)
    map_dir.mkdir(parents=True, exist_ok=True)

    # 1. Moran Saçılım Grafiği (Moran Scatterplot)
    y_std = (y - y.mean()) / y.std()
    wy_std = w.sparse.dot(y_std)

    fig, ax = plt.subplots(figsize=(7.5, 6), dpi=300)
    ax.scatter(y_std, wy_std, c="#1565C0", alpha=0.65, edgecolors="white", linewidth=0.4, s=36)
    ax.axhline(0, color="gray", linestyle="--", linewidth=1)
    ax.axvline(0, color="gray", linestyle="--", linewidth=1)
    x_line = np.linspace(y_std.min(), y_std.max(), 100)
    ax.plot(x_line, mi_raw.I * x_line, color="#C62828", linewidth=2, label=f"Eğim = Moran's I ({mi_raw.I:.3f})")
    ax.set_title(
        f"Global Moran's I Saçılım Grafiği — {district} ({province})\n"
        f"I = {mi_raw.I:.4f} | z = {mi_raw.z_sim:.2f} | p = {mi_raw.p_sim:.4f} (999 permütasyon)",
        fontsize=11, fontweight="bold",
    )
    ax.set_xlabel("Standartlaştırılmış Birim Fiyat (unit_tl_m2)")
    ax.set_ylabel("Mekânsal Gecikme (Komşu Ortalaması)")
    ax.legend(loc="upper left")
    ax.grid(True, linestyle=":", alpha=0.5)
    plt.tight_layout()
    plt.savefig(fig_dir / "moran_scatterplot.png", dpi=300)
    plt.close(fig)

    # 2. LISA (Local Moran's I) Küme Haritası
    lisa = Moran_Local(y, w, permutations=999, seed=random_state, n_jobs=1)
    sig = lisa.p_sim < 0.05
    # q: 1=HH, 2=LH, 3=LL, 4=HL
    labels = np.where(
        ~sig,
        "Anlamsız (p ≥ 0.05)",
        np.select(
            [lisa.q == 1, lisa.q == 2, lisa.q == 3, lisa.q == 4],
            ["Yüksek-Yüksek (HH)", "Düşük-Yüksek (LH)", "Düşük-Düşük (LL)", "Yüksek-Düşük (HL)"],
            default="Anlamsız (p ≥ 0.05)",
        ),
    )
    gdf["lisa_cluster"] = labels
    gdf["lisa_p"] = np.round(lisa.p_sim, 4)

    cluster_counts = gdf["lisa_cluster"].value_counts().to_dict()
    summary["lisa_cluster_counts"] = {str(k): int(v) for k, v in cluster_counts.items()}

    with open(fig_dir / "moran_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    palette = {
        "Yüksek-Yüksek (HH)": "#D32F2F",
        "Düşük-Düşük (LL)": "#1976D2",
        "Yüksek-Düşük (HL)": "#F57C00",
        "Düşük-Yüksek (LH)": "#64B5F6",
        "Anlamsız (p ≥ 0.05)": "#BDBDBD",
    }

    fig, ax = plt.subplots(figsize=(10, 8), dpi=300)
    bnd_path = root / "data" / "vectors" / "study_area_boundary.gpkg"
    if bnd_path.exists():
        bnd = gpd.read_file(bnd_path).to_crs(crs_proj)
        bnd.plot(ax=ax, color="#FAFAFA", edgecolor="#424242", linewidth=1.4)

    for cname, color in palette.items():
        sub = gdf[gdf["lisa_cluster"] == cname]
        if len(sub) > 0:
            sub.plot(
                ax=ax, color=color, edgecolor="black", linewidth=0.35,
                markersize=42 if cname != "Anlamsız (p ≥ 0.05)" else 22,
                alpha=0.9 if cname != "Anlamsız (p ≥ 0.05)" else 0.55,
                label=f"{cname} (n={len(sub)})",
            )

    ax.set_title(
        f"LISA Yerel Mekânsal Özilişki (Küme) Haritası — {district} ({province})\n"
        f"Global Moran's I = {mi_raw.I:.3f} (p = {mi_raw.p_sim:.4f}) | Projeksiyon: {crs_proj}",
        fontsize=11, fontweight="bold", pad=12,
    )
    ax.set_xlabel("Doğu / Easting (m)")
    ax.set_ylabel("Kuzey / Northing (m)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="lower right", frameon=True, title="LISA Kümeleri (p < 0.05)")
    ax.annotate(
        "K", xy=(0.95, 0.94), xytext=(0.95, 0.85),
        xycoords="axes fraction", textcoords="axes fraction",
        ha="center", va="center", fontsize=12, fontweight="bold",
        arrowprops=dict(facecolor="black", width=4, headwidth=12),
    )

    plt.tight_layout()
    plt.savefig(map_dir / "02_lisa_kume_haritasi.png", dpi=300)
    plt.close(fig)

    print(f"[OK] Global Moran's I = {mi_raw.I:.4f} (p = {mi_raw.p_sim:.4f}, z = {mi_raw.z_sim:.2f})")
    print(f"[OK] LISA kümeleri: {str(cluster_counts).replace('≥', '>=')}")
    print(f"[OK] Çıktılar kaydedildi: {fig_dir / 'moran_scatterplot.png'} ve {map_dir / '02_lisa_kume_haritasi.png'}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", type=Path, help="Birim fiyat sütunu içeren anonim GeoPackage veya GeoJSON")
    project_root = Path(__file__).resolve().parent.parent
    run_spatial_autocorrelation(project_root, parser.parse_args().points)
