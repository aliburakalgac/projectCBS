"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 1
Manuel İlan Verisi Kalite Denetimi, Gizlilik Ayrıştırması, value_points ve
Kartografik Sentinel-2 RGB Haritası Üretici.

Girdi:
  - data/raw/ilan_toplama_sablonu.xlsx (veya --input ile verilen .xlsx/.csv)
  - config/project_config.yaml
  - (Varsa) data/vectors/study_area_boundary.gpkg
  - (Varsa) data/rasters/s2_rgb_10m.tif

Çıktılar:
  - [ÖZEL - GİT DIŞI] data/raw/ozel_rapor_eki_referans.xlsx  (PARSEL_ID <-> Gerçek İlan No <-> URL)
  - [HALKA AÇIK]      data/processed/value_points.csv
  - [HALKA AÇIK]      data/processed/value_points.geojson
  - [HALKA AÇIK]      data/processed/listing_cleaning_summary.json
  - [HALKA AÇIK]      outputs/maps/01_calisma_alani_sentinel2_rgb.png (s2_rgb_10m.tif varsa)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.modules.listing_schema import LISTING_CATEGORIES

PHONE_REGEX = re.compile(r"(?<!\d)(?:\+90|0)?\s*5\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")
LISTING_URL_REGEX = re.compile(r"https?://[^/\s]+/[^\s]+", re.I)


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def clean_numeric(series: pd.Series, *, grouped: bool = False) -> pd.Series:
    """Türkçe binlik/ondalık ayraçlarını ve metin eklerini (TL, m2 vb.) temizler."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")

    def _parse(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip()
        if not s or s.lower() in {"belirtilmemiş", "belirtilmemis", "yok", "nan", "none", "-"}:
            return np.nan
        if isinstance(val, (int, float, np.number)):
            return float(val)
        s = re.sub(r"^\s*₺\s*|\s*(?:TL|₺|m[²2]?)\s*$", "", s, flags=re.I)
        s = re.sub(r"(?<=\d)\s+(?=\d{3}(?:\D|$))", "", s)
        if re.fullmatch(r"[+-]?\d{1,3}(?:\.\d{3})+(?:,\d+)?", s) and (grouped or "," in s):
            s = s.replace(".", "")
        if not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", s):
            return np.nan
        s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return np.nan

    return series.map(_parse)


def run_cleaning(input_path: Path, root: Path, *, preview: bool = False) -> dict[str, int]:
    import geopandas as gpd
    from shapely.geometry import Point

    cfg = load_config(root)
    crs_geo = cfg["study_area"]["crs_geographic"]
    crs_proj = cfg["study_area"]["crs_projected"]

    print(f"[1/6] Ham veri okunuyor: {input_path}")
    is_excel = input_path.suffix.lower() in {".xlsx", ".xls"}
    if is_excel:
        df = pd.read_excel(input_path, sheet_name="ILAN_VERISI", header=1, dtype={"gercek_ilan_no": str})
    else:
        df = pd.read_csv(input_path, dtype={"gercek_ilan_no": str})

    # Boş satırları ve örnek satırı temizle
    df = df.dropna(how="all").copy()
    if "gercek_ilan_no" in df.columns:
        df = df[~df["gercek_ilan_no"].astype(str).str.startswith("ORNEK_")].copy()

    required_cols = [
        "gercek_ilan_no", "url", "ilan_tarihi", "toplama_tarihi", "imar_durumu",
        "m2", "fiyat_tl", "kaks_emsal", "gabari", "tapu_durumu",
        "kimden", "latitude", "longitude",
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Eksik zorunlu sütunlar: {missing}")

    if input_path.suffix.lower() == ".xlsx":
        url_text = df["url"].astype("string").str.strip()
        links_to_read = df.index[~url_text.str.fullmatch(LISTING_URL_REGEX, na=False)]
        if len(links_to_read):
            from openpyxl import load_workbook

            workbook = load_workbook(input_path, keep_links=False)
            try:
                sheet = workbook["ILAN_VERISI"]
                url_column = int(df.columns.get_loc("url")) + 1
                for index in links_to_read:
                    hyperlink = sheet.cell(row=int(index) + 3, column=url_column).hyperlink
                    if hyperlink and hyperlink.target and LISTING_URL_REGEX.fullmatch(hyperlink.target):
                        df.at[index, "url"] = hyperlink.target
            finally:
                workbook.close()

    initial_n = len(df)
    print(f"    Ham kayıt sayısı: {initial_n}")

    # Kişisel veri (telefon numarası) taraması
    phone_hits = 0
    text_fields = {"imar_durumu", "tapu_durumu", "kimden", "mahalle_not"}
    for col in sorted(text_fields & set(df.columns)):
        hits = df[col].astype(str).str.contains(PHONE_REGEX, na=False).sum()
        phone_hits += int(hits)
    if phone_hits > 0:
        raise ValueError(f"{phone_hits} hücrede telefon numarası benzeri ifade var. Ham dosyayı düzeltin.")
    else:
        print("    [OK] Kişisel telefon numarası sızıntısı tespit edilmedi.")

    # Sayısal dönüşümler
    for num_col in ["m2", "fiyat_tl", "kaks_emsal", "gabari", "latitude", "longitude"]:
        df[num_col] = clean_numeric(df[num_col], grouped=num_col in {"m2", "fiyat_tl"})

    # Tarih standartlaştırma
    for col in ("ilan_tarihi", "toplama_tarihi"):
        df[col] = pd.to_datetime(df[col], errors="coerce", dayfirst=True, format="mixed").dt.strftime("%Y-%m-%d").astype("string")
    for col in ("gercek_ilan_no", "url", "imar_durumu", "tapu_durumu", "kimden"):
        df[col] = df[col].astype("string").str.strip()

    # Temel geçerlilik filtreleri
    checks = {
        "alan": np.isfinite(df["m2"]) & df["m2"].gt(0),
        "fiyat": np.isfinite(df["fiyat_tl"]) & df["fiyat_tl"].gt(0),
        "enlem/boylam": df["latitude"].between(-90, 90) & df["longitude"].between(-180, 180),
        "ilan/toplama tarihi": df["ilan_tarihi"].notna() & df["toplama_tarihi"].notna()
        & df["ilan_tarihi"].le(df["toplama_tarihi"]),
        "ilan numarası": df["gercek_ilan_no"].fillna("").ne(""),
        "ilan adresi": df["url"].str.fullmatch(LISTING_URL_REGEX, na=False),
    }
    for col, allowed in LISTING_CATEGORIES.items():
        checks[col] = df[col].isin(allowed)
    study = cfg["study_area"]
    for column, start_key, end_key in (
        ("ilan_tarihi", "listing_publication_start", "listing_publication_end"),
        ("toplama_tarihi", "listing_collection_start", "listing_collection_end"),
    ):
        if study.get(start_key):
            checks[f"{column} alt sınırı"] = df[column].ge(str(study[start_key]))
        if study.get(end_key):
            checks[f"{column} üst sınırı"] = df[column].le(str(study[end_key]))
    row_offset = 3 if is_excel else 2

    def report_rows(label: str, index: pd.Index) -> None:
        if len(index):
            rows = ", ".join(str(i + row_offset) for i in index[:20])
            print(f"    {label}: {len(index)} satır. İlk satır numaraları: {rows}")

    valid_mask = pd.Series(True, index=df.index)
    for label, check in checks.items():
        check = check.fillna(False)
        report_rows(label, check.index[~check])
        valid_mask &= check
    dropped_invalid = int((~valid_mask).sum())
    df = df[valid_mask].copy()

    # Çift kayıt temizliği (URL ve Gerçek İlan No)
    before_dedup = len(df)
    duplicate_candidates = df.index
    df = df.drop_duplicates(subset=["url"], keep="first")
    df = df.drop_duplicates(subset=["gercek_ilan_no"], keep="first")
    repeated_coordinates = df.duplicated(subset=["latitude", "longitude"], keep=False)
    if repeated_coordinates.any():
        df = df.loc[~repeated_coordinates].copy()
    dropped_dups = before_dedup - len(df)
    report_rows("tekrarlanan ilan veya koordinat", duplicate_candidates.difference(df.index))

    # Hedef değişken hesabı: unit_tl_m2 = Fiyat / m2
    df["unit_tl_m2"] = (df["fiyat_tl"] / df["m2"]).round(2)

    # GeoDataFrame oluştur
    gdf = gpd.GeoDataFrame(
        df,
        geometry=[Point(xy) for xy in zip(df["longitude"], df["latitude"])],
        crs=crs_geo,
    )

    # Yakın konumlarda aynı kadastro parselinin çelişen ilanlarını incelemeye ayır.
    parcel_fields = ["mahalle_not", "ada", "parsel"]
    if set(parcel_fields).issubset(gdf.columns):
        parcel_keys = gdf[parcel_fields].astype("string").apply(lambda col: col.str.strip().str.casefold())
        complete = parcel_keys.notna().all(axis=1) & ~parcel_keys.isin(["", "-", "belirtilmemiş"]).any(axis=1)
        candidates = complete & parcel_keys.duplicated(keep=False)
        parcels = gdf.loc[candidates, ["geometry"]].to_crs(crs_proj).join(parcel_keys.loc[candidates])
        if not parcels.empty:
            matches = gpd.sjoin(parcels, parcels, predicate="dwithin", distance=30, on_attribute=parcel_fields)
            conflict_rows = matches.index[matches.index != matches["index_right"]].unique()
            report_rows("30 m içinde aynı mahalle/ada/parsel", conflict_rows)
            gdf = gdf.drop(index=conflict_rows)
            dropped_dups += len(conflict_rows)

    # İlçe sınırı kontrolü (varsa)
    boundary_path = root / "data" / "vectors" / "study_area_boundary.gpkg"
    outside_n = 0
    water_path = boundary_path.with_name("water_mask.gpkg")
    if not boundary_path.is_file() or not water_path.is_file():
        if not preview:
            raise FileNotFoundError("Çalışma alanı sınırı ve su maskesi gerekli. Önce OSM katmanlarını hazırlayın.")
        print("    Çalışma alanı ve su maskesi henüz hazır değil. Mekânsal kontrol bekliyor.")
    else:
        boundary = gpd.read_file(boundary_path).to_crs(crs_geo)
        if boundary.empty:
            raise ValueError("Çalışma alanı sınırı boş.")
        water = gpd.read_file(water_path).to_crs(crs_geo)
        inside_mask = gdf.geometry.covered_by(boundary.geometry.union_all())
        if not water.empty:
            inside_mask &= ~gdf.geometry.intersects(water.geometry.union_all())
        outside_n = int((~inside_mask).sum())
        report_rows("sınır dışında veya su üstünde", gdf.index[~inside_mask])
        gdf = gdf[inside_mask].copy()

    summary = {
        "input_rows": initial_n,
        "invalid_rows": dropped_invalid,
        "duplicate_or_conflicting_rows": dropped_dups,
        "out_of_area_or_water_rows": outside_n,
        "retained_rows": len(gdf),
    }
    print(f"[2/6] Temizlik özeti: Başlangıç={initial_n}, Geçersiz={dropped_invalid}, Çift={dropped_dups}, Konumdan elenen={outside_n}, Kalan={len(gdf)}")
    if preview:
        if not gdf.empty:
            for label, col in (("İlan yayın aralığı", "ilan_tarihi"), ("Veri toplama aralığı", "toplama_tarihi")):
                print(f"    {label}: {gdf[col].min()} – {gdf[col].max()}")
        print("Ön kontrol tamamlandı. Dosya yazılmadı.")
        return summary
    if len(gdf) < 300:
        raise ValueError(f"Net geçerli ilan sayısı {len(gdf)}. En az 300 gerekli. Çıktı yazılmadı.")
    print(f"    [OK] En az 300 ilan koşulu sağlandı: {len(gdf)} parsel.")

    # Projeksiyonlu koordinatlar (x, y)
    gdf_utm = gdf.to_crs(crs_proj)
    gdf["x"] = gdf_utm.geometry.x.round(2)
    gdf["y"] = gdf_utm.geometry.y.round(2)

    # Anonim kimlik üretimi (PARSEL_0001...)
    gdf = gdf.reset_index(drop=True)
    gdf.insert(0, "ilan_no", [f"PARSEL_{i:04d}" for i in range(1, len(gdf) + 1)])


    # [ÖZEL RAPOR EKİ] Gerçek İlan No + URL eşleşme tablosu (data/raw -> GITIGNORE'DA!)
    private_ref = gdf[["ilan_no", "gercek_ilan_no", "ilan_tarihi", "url"]].copy()
    if "toplama_tarihi" in gdf.columns:
        private_ref["toplama_tarihi"] = gdf["toplama_tarihi"]
    private_out = root / "data" / "raw" / "ozel_rapor_eki_referans.xlsx"
    private_out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(private_out, engine="openpyxl") as writer:
        private_ref.to_excel(writer, index=False)
        for row in writer.sheets["Sheet1"].iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"
    print(f"[3/6] Özel Rapor Eki (Git dışı) kaydedildi: {private_out}")

    # [HALKA AÇIK - ANONİM] URL ve gerçek İlan No kesinlikle çıkarılır!
    public_cols = [
        "ilan_no", "ilan_tarihi", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2",
        "kaks_emsal", "gabari", "tapu_durumu", "kimden",
        "latitude", "longitude", "x", "y",
    ]
    public_gdf = gdf[public_cols + ["geometry"]].copy()

    proc_dir = root / "data" / "processed"
    proc_dir.mkdir(parents=True, exist_ok=True)
    csv_out = proc_dir / "value_points.csv"
    geojson_out = proc_dir / "value_points.geojson"

    public_gdf.drop(columns=["geometry"]).to_csv(csv_out, index=False, encoding="utf-8-sig")
    public_gdf.to_file(geojson_out, driver="GeoJSON")
    (proc_dir / "listing_cleaning_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"[4/6] Adım 2 çıktıları kaydedildi:\n      - {csv_out}\n      - {geojson_out}")

    # Sentinel-2 RGB kartografik haritası (eğer GEE çıktısı indirilmişse)
    rgb_path = root / "data" / "rasters" / "s2_rgb_10m.tif"
    if rgb_path.exists():
        print("[5/6] Kartografik Sentinel-2 RGB haritası üretiliyor...")
        generate_sentinel2_map(rgb_path, public_gdf.to_crs(crs_proj), boundary_path, cfg, root)
    else:
        print(f"[5/6] Not: {rgb_path.name} henüz klasörde yok; indirilince Sentinel-2 haritası otomatik üretilecek.")

    print("[6/6] Modül 1 tamamlandı.")
    return summary


def generate_sentinel2_map(rgb_path: Path, points_utm, boundary_path: Path, cfg: Dict[str, Any], root: Path) -> None:
    import rasterio
    from rasterio.plot import show
    import geopandas as gpd
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(10, 8), dpi=300)
    with rasterio.open(rgb_path) as src:
        show(src, ax=ax)
        points_utm = points_utm.to_crs(src.crs)

    if boundary_path.exists():
        bnd = gpd.read_file(boundary_path).to_crs(points_utm.crs)
        bnd.boundary.plot(ax=ax, color="#FFEB3B", linewidth=1.8, label="Çalışma Alanı Sınırı")

    points_utm.plot(
        ax=ax, color="#E53935", edgecolor="white", linewidth=0.4, markersize=22, alpha=0.85,
        label=f"Satılık Arsa İlanları (n={len(points_utm)})",
    )

    district = cfg["study_area"]["district"]
    province = cfg["study_area"]["province"]
    s2_date = cfg["study_area"]["sentinel2_image_date"]
    crs_code = points_utm.crs.to_string()

    ax.set_title(
        f"{district} ({province}) Çalışma Alanı — Sentinel-2 RGB Görüntüsü ve İlan Konumları\n"
        f"Görüntü Tarihi: {s2_date} | Projeksiyon: {crs_code}",
        fontsize=11, fontweight="bold", pad=12,
    )
    ax.set_xlabel("Doğu / Easting (m)")
    ax.set_ylabel("Kuzey / Northing (m)")
    ax.grid(True, linestyle="--", alpha=0.35, color="white")
    ax.legend(loc="lower right", framealpha=0.9)

    # Kuzey Oku (North Arrow)
    ax.annotate(
        "K", xy=(0.95, 0.94), xytext=(0.95, 0.85),
        xycoords="axes fraction", textcoords="axes fraction",
        ha="center", va="center", fontsize=12, fontweight="bold", color="white",
        arrowprops=dict(facecolor="white", edgecolor="black", width=4, headwidth=12),
    )

    out_png = root / "outputs" / "maps" / "01_calisma_alani_sentinel2_rgb.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(out_png, dpi=300)
    plt.close(fig)
    print(f"    [OK] Kartografik Sentinel-2 haritası kaydedildi: {out_png}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Modül 1: İlan verisi temizleme ve value_points üretimi")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "raw" / "ilan_toplama_sablonu.xlsx",
        help="Manuel doldurulmuş Excel/CSV dosyası",
    )
    parser.add_argument("--preview", action="store_true", help="Kayıtları kontrol et, çıktı dosyası yazma")
    args = parser.parse_args()
    project_root = Path(__file__).resolve().parent.parent
    run_cleaning(args.input, project_root, preview=args.preview)
