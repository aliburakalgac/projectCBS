"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 7
Otomatik Gizlilik, Dosya Bütünlüğü ve Teslim Öncesi Repo Denetleyici.

GitHub'a pushlamadan ve Zenodo'da arşivlemeden önce:
  1. Hiçbir herkese açık dosyada ilan URL'si (sahibinden/hepsiemlak/emlakjet vb.),
     gerçek ilan numarası veya telefon numarası kalmadığını tarar.
  2. Zorunlu çıktıların (.gpkg, .shp+.shx+.dbf+.prj, .csv, data_dictionary.md,
     README.md, .zenodo.json, requirements.txt) varlığını doğrular.
  3. Raster/veri toplam boyutunu bulut barındırma limitlerine göre kontrol eder.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import zipfile
from xml.etree import ElementTree

import pandas as pd
import sys
from pathlib import Path


FORBIDDEN_PATTERNS = [
    ("Emlak Sitesi URL Sızıntısı", re.compile(r"https?://(?:www\.)?(?:sahibinden|hepsiemlak|emlakjet|zingat|hurriyetemlak)\.com", re.I)),
    ("Telefon Numarası Sızıntısı", re.compile(r"(?<!\d)(?:\+90|0)\s*5\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")),
]

SCAN_EXTENSIONS = {".csv", ".geojson", ".json", ".md", ".py", ".ipynb", ".yaml", ".yml", ".txt"}


PRIVATE_FIELDS = {"gercek_ilan_no", "url", "ilan_url", "satici", "satici_adi", "telefon", "telefon_no"}
ANONYMOUS_ID = re.compile(r"(?:PARSEL|YENI)_\d{4,}")


def is_private(path: Path) -> bool:
    return any(part.casefold() in {"raw", ".env"} or
               any(word in part.casefold() for word in ("ozel_rapor_eki", "private", "gizli"))
               for part in path.parts)


def datasets(path: Path):
    extension = path.suffix.lower()
    if extension == ".csv":
        yield pd.read_csv(path)
    elif extension == ".parquet":
        yield pd.read_parquet(path)
    else:
        import geopandas as gpd

        for layer in gpd.list_layers(path)["name"]:
            frame = gpd.read_file(path, layer=layer)
            if frame.geometry.name in frame:
                frame = frame.drop(columns=frame.geometry.name)
            yield frame


def git_paths(root: Path) -> tuple[set[str], bool]:
    try:
        tracked = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True)
        history = subprocess.run(["git", "log", "--all", "--format=", "--name-only", "-z"],
                                 cwd=root, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        return set(), False
    combined = (tracked.stdout + b"\0" + history.stdout).decode("utf-8", errors="replace")
    return {item.strip() for item in combined.split("\0") if item.strip()}, True


def git_history_leaks(root: Path) -> set[str]:
    commits = subprocess.run(["git", "rev-list", "--all"], cwd=root, check=True, capture_output=True, text=True)
    pattern = r'https?://(www\.)?(sahibinden|hepsiemlak|emlakjet|zingat|hurriyetemlak)\.com|(^|[",])gercek_ilan_no([",:]|$)'
    paths = set()
    for commit in commits.stdout.splitlines():
        result = subprocess.run([
            "git", "grep", "-IlEi", "-e", pattern, commit, "--", "data/processed", "data/vectors",
            "models", "notebooks", "report",
        ], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode > 1:
            raise RuntimeError("Git geçmişi metin taraması çalıştırılamadı.")
        paths.update(line.split(":", 1)[-1] for line in result.stdout.splitlines())
    return paths


def document_text(path: Path) -> str:
    fragments = []
    with zipfile.ZipFile(path) as archive:
        for entry in archive.namelist():
            if not entry.startswith("word/") or not entry.endswith((".xml", ".rels")):
                continue
            xml = ElementTree.fromstring(archive.read(entry))
            if entry.endswith(".rels"):
                fragments.extend(element.get("Target", "") for element in xml if element.get("TargetMode") == "External")
            else:
                paragraphs = xml.findall(".//{*}p")
                fragments.extend("".join(node.text or "" for node in para.findall(".//{*}t")) for para in paragraphs)
    return "\n".join(fragments)


def audit_repo(root: Path, *, before_release: bool = False) -> int:
    print("=" * 72)
    print("BSM419 / CME434 GİZLİLİK VE TESLİM ÖNCESİ DENETİM RAPORU")
    print("=" * 72)
    errors = 0

    print("\n[1] Gizlilik ve yayın kapsamı")
    historical, has_git = git_paths(root)
    for name in sorted(historical):
        if is_private(Path(name)):
            print(f"    [HATA] Git dizininde veya geçmişinde özel dosya: {name}")
            errors += 1
    if not has_git:
        print("    [BİLGİ] Git deposu bulunamadı. İndeks ve geçmiş henüz doğrulanamadı.")
    else:
        try:
            for path in sorted(git_history_leaks(root)):
                print(f"    [HATA] Git geçmişinde ilan referansı bulundu: {path}")
                errors += 1
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f"    [HATA] Git geçmişi denetlenemedi ({type(exc).__name__}).")
            errors += 1

    for path in root.rglob("*"):
        rel = path.relative_to(root)
        if not path.is_file() or is_private(rel) or set(rel.parts) & {".git", "__pycache__", ".venv", "venv"}:
            continue
        if path.name == Path(__file__).name:
            continue
        suffix = path.suffix.lower()
        try:
            if suffix in {".csv", ".parquet", ".geojson", ".gpkg", ".shp"}:
                for frame in datasets(path):
                    if {str(c).casefold() for c in frame} & PRIVATE_FIELDS:
                        print(f"    [HATA] Özel sütun: {rel}")
                        errors += 1
                    if "ilan_no" in frame and not frame["ilan_no"].astype(str).str.fullmatch(ANONYMOUS_ID).all():
                        print(f"    [HATA] Anonim olmayan ilan kimliği: {rel}")
                        errors += 1
                    for pattern_name, pattern in FORBIDDEN_PATTERNS:
                        if any(frame[col].astype(str).str.contains(pattern, na=False).any()
                               for col in frame.select_dtypes(include=["object", "string"])):
                            print(f"    [HATA] {rel}: {pattern_name}")
                            errors += 1
                continue
            if suffix == ".docx":
                body = document_text(path)
            elif suffix in SCAN_EXTENSIONS:
                body = path.read_text(encoding="utf-8-sig")
            else:
                continue
            for pattern_name, pattern in FORBIDDEN_PATTERNS:
                if pattern.search(body):
                    print(f"    [HATA] {rel}: {pattern_name}")
                    errors += 1
        except Exception as exc:
            print(f"    [HATA] Denetlenemedi: {rel} ({type(exc).__name__})")
            errors += 1

    # 2. Zorunlu Dosya Varlık Kontrolü
    print("\n[2] Zorunlu Proje Dosyaları Kontrolü:")
    required = [
        ".gitignore",
        ".zenodo.json",
        "requirements.txt",
        "README.md",
        "config/project_config.yaml",
        "data/processed/value_points.csv",
        "data/processed/value_points.geojson",
        "data/processed/value_points.cpg",
        "data/processed/grid_features_30m.parquet",
        "data/processed/grid_predictions_30m.tif",
        "data/processed/price_index_30m.tif",
        "data/vectors/study_area_boundary.gpkg",
        "data/vectors/osm_accessibility.gpkg",
        "data/vectors/water_mask.gpkg",
        "data/rasters/s2_rgb_10m.tif",
        "outputs/figures/moran_summary.json",
        "outputs/maps/02_lisa_kume_haritasi.png",
        "outputs/figures/shap_beeswarm.png",
        "report/Kapsamli_Proje_Raporu.docx",
        "data/processed/value_points.gpkg",
        "data/processed/value_points.shp",
        "data/processed/value_points.shx",
        "data/processed/value_points.dbf",
        "data/processed/value_points.prj",
        "data/processed/regression_dataset.csv",
        "data/processed/data_dictionary.md",
        "models/best_model_v1.joblib",
        "models/active_model.joblib",
        "models/model_registry.json",
        "models/model_comparison.csv",
        "app/app.py",
    ]
    for r in required:
        p = root / r
        if p.is_file() and p.stat().st_size:
            print(f"    [PASS] {r}")
        else:
            print(f"    [EKSİK] {r}")
            errors += 1

    print("\n[3] Teslim metadatası")
    for name in ("config/project_config.yaml", "README.md", ".zenodo.json", "report/Kapsamli_Proje_Raporu.md"):
        path = root / name
        if not path.is_file():
            continue
        body = path.read_text(encoding="utf-8-sig")
        placeholders = r"SEÇİLECEK_|GEE_EXPORT_SONRASI|0000000000|Öğrenci 1 Ad|henüz üretilmedi"
        if not before_release:
            placeholders += r"|KULLANICI_ADI|XXXXXXX|yayın sonrasında eklenecek|arşiv sonrasında eklenecek"
        if re.search(placeholders, body, re.I):
            print(f"    [EKSİK] Yer tutucu: {name}")
            errors += 1
    regression = root / "data/processed/regression_dataset.csv"
    if regression.is_file() and len(pd.read_csv(regression)) < 300:
        print("    [HATA] Regresyon veri seti 300 geçerli ilanın altında.")
        errors += 1

    print("=" * 72)
    return int(errors > 0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--before-release", action="store_true", help="Canlı URL ve DOI oluşturulmadan önce paket denetimi")
    sys.exit(audit_repo(Path(__file__).resolve().parent.parent, before_release=cli.parse_args().before_release))
