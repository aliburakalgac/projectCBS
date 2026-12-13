"""GEE dışa aktarma kodunu ve final veri hattını tek giriş noktasından hazırlar."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import rasterio
import yaml
from rasterio.crs import CRS
from shapely.geometry import mapping


def generate_gee(root: Path, study: dict) -> Path:
    boundary = gpd.read_file(root / "data/vectors/study_area_boundary.gpkg").to_crs(4326)
    geometry = boundary.geometry.union_all()
    if geometry.is_empty or geometry.geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError("GEE için geçerli bir çalışma alanı poligonu gerekli.")
    template_path = root / "gee/01_sentinel2_and_rasters.js"
    template = template_path.read_text(encoding="utf-8")
    template = template.replace("var STUDY_BOUNDARY = null;", f"var STUDY_BOUNDARY = {json.dumps(mapping(geometry))};")
    template = re.sub(r"var UTM_EPSG = '[^']+';", lambda _: f"var UTM_EPSG = {json.dumps(study['crs_projected'])};", template)
    template = re.sub(r"var DISTRICT_NAME = '[^']+';", lambda _: f"var DISTRICT_NAME = {json.dumps(study['district'], ensure_ascii=False)};", template)
    out = root / "gee/gee_hazir.js"
    out.write_text(template, encoding="utf-8")
    return out


def sync_release_metadata(root: Path, cfg: dict) -> None:
    team = cfg["team_members"]
    if not 1 <= len(team) <= 4 or any(
        not member["name"].strip() or not member["student_id"].strip()
        or "Öğrenci 1 Ad" in member["name"] or member["student_id"] == "0000000000"
        for member in team
    ):
        raise ValueError("Yayın için bir ila dört gerçek üye adı ve öğrenci numarası gerekli.")
    links = cfg["links"]
    lines = [
        "<!-- TESLIM_BILGILERI_BASLA -->", "",
        f"**Danışman:** {cfg['project']['advisor_name_only']}",
        "", "| Ad soyad | Öğrenci numarası |", "|---|---|",
        *(f"| {member['name']} | {member['student_id']} |" for member in team), "",
    ]
    for name, key in (("GitHub deposu", "github_repo"), ("Canlı uygulama", "live_app_url")):
        url = links.get(key)
        if url and url.startswith("https://") and "KULLANICI_ADI" not in url:
            lines.append(f"- [{name}]({url})")
        else:
            lines.append(f"- {name} yayın sonrasında eklenecek.")
    doi = links.get("zenodo_doi")
    if doi and re.fullmatch(r"10\.\d+/zenodo\.\d+", doi):
        lines.append(f"- [![DOI](https://zenodo.org/badge/DOI/{doi}.svg)](https://doi.org/{doi})")
    else:
        lines.append("- Zenodo DOI arşiv sonrasında eklenecek.")
    lines += ["", "<!-- TESLIM_BILGILERI_BITIR -->"]
    readme = root / "README.md"
    original = readme.read_text(encoding="utf-8")
    updated, n = re.subn(r"<!-- TESLIM_BILGILERI_BASLA -->.*?<!-- TESLIM_BILGILERI_BITIR -->",
                         lambda _: "\n".join(lines), original, flags=re.S)
    if n != 1:
        raise ValueError("README teslim bilgileri bölümü bulunamadı.")
    zenodo = root / ".zenodo.json"
    metadata = json.loads(zenodo.read_text(encoding="utf-8"))
    metadata["creators"] = [
        {"name": member.get("zenodo_name") or member["name"],
         "affiliation": cfg["project"]["university"]}
        for member in team
    ]
    metadata["notes"] = cfg["project"]["advisor"]
    readme.write_text(updated, encoding="utf-8")
    zenodo.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def check_raster_exports(paths: list[Path], projected_crs: str) -> None:
    reference = None
    crs = CRS.from_user_input(projected_crs)
    for path in paths:
        rgb = path.name == "s2_rgb_10m.tif"
        size = 10 if rgb else 30
        with rasterio.open(path) as src:
            if src.crs != crs or src.res != (size, size) or src.count != (3 if rgb else 1):
                raise ValueError(f"GeoTIFF dışa aktarma ayarı uyuşmuyor: {path.name}")
            if rgb:
                continue
            signature = (src.transform, src.width, src.height)
            if reference is None:
                reference = signature
            elif signature != reference:
                raise ValueError(f"30 m rasterlar aynı ızgara ve kapsama sahip olmalı: {path.name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["ilan-kontrol", "osm", "gee", "run", "metadata", "audit"])
    parser.add_argument("--input", type=Path, help="Manuel ilan Excel/CSV dosyası")
    parser.add_argument("--before-release", action="store_true", help="Yayın bağlantıları oluşmadan önce denetle")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    cfg = yaml.safe_load((root / "config/project_config.yaml").read_text(encoding="utf-8"))
    study = cfg["study_area"]
    env_py = [sys.executable, "-B"]

    if args.stage in {"osm", "gee", "run"}:
        if any(not study.get(key) or str(study[key]).startswith("SEÇİLECEK") for key in ("district", "province", "osm_query")):
            parser.error("Önce config/project_config.yaml içindeki il, ilçe ve OSM sorgusunu doldurun.")
    if args.stage == "ilan-kontrol":
        params = ["--input", str(args.input.resolve())] if args.input else []
        subprocess.run([*env_py, "scripts/01_clean_and_value_points.py", "--preview", *params], cwd=root, check=True)
    elif args.stage == "osm":
        subprocess.run([*env_py, "scripts/02_fetch_osm_layers.py"], cwd=root, check=True)
    elif args.stage == "gee":
        print(generate_gee(root, study))
    elif args.stage == "metadata":
        sync_release_metadata(root, cfg)
        subprocess.run([*env_py, "report/build_docx_report.py"], cwd=root, check=True)
    elif args.stage == "audit":
        params = ["--before-release"] if args.before_release else []
        raise SystemExit(subprocess.run([*env_py, "scripts/07_privacy_and_repo_audit.py", *params], cwd=root).returncode)
    else:
        raster_dir = root / "data/rasters"
        sys.path.insert(0, str(root))
        from app.modules.local_gis import RASTER_FILES

        required = [raster_dir / name for name in ("s2_rgb_10m.tif", *RASTER_FILES.values())]
        required.extend(root / "data/vectors" / name for name in (
            "study_area_boundary.gpkg", "water_mask.gpkg", "osm_accessibility.gpkg",
        ))
        missing = [str(path.relative_to(root)) for path in required if not path.is_file()]
        if missing:
            parser.error("Eksik katmanlar: " + ", ".join(missing))
        check_raster_exports([path for path in required if path.suffix == ".tif"], study["crs_projected"])
        date_fields = ("listing_publication_start", "listing_publication_end", "listing_collection_start",
                       "listing_collection_end", "sentinel2_image_date")
        if any(not study.get(key) for key in date_fields) or str(study["sentinel2_image_date"]).startswith("GEE_EXPORT"):
            parser.error("İlan yayın/toplama aralıklarını ve Sentinel-2 sahne tarihlerini ayarlara yazın.")
        pipeline = [
            "scripts/01_clean_and_value_points.py", "scripts/03_extract_all_features.py",
            "scripts/04_moran_and_lisa_analysis.py", "scripts/05_train_tune_spatial_cv_shap.py",
            "scripts/06_generate_30m_value_maps.py", "report/build_docx_report.py",
        ]
        for script in pipeline:
            params = ["--input", str(args.input.resolve())] if args.input and script == pipeline[0] else []
            subprocess.run([*env_py, script, *params], cwd=root, check=True)


if __name__ == "__main__":
    main()
