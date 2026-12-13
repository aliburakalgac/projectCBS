"""Gerçek ilan veya dış ağ gerektirmeyen uçtan uca veri hattı testi."""

import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd
import rasterio
import yaml
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, box
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.modules.local_gis import OSM_LAYERS, RASTER_FILES, LocalGISEngine
from app.modules.map_views import add_price_index_layer, create_base_map
from app.modules.upload_retrain import retrain_active_model, validate_and_enrich_upload

CRS = "EPSG:32636"
WEST, SOUTH = 474000, 4566000


def run_script(name, function, *args):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, function)(*args)


def prepare_fixture(root: Path):
    for folder in ("config", "scripts", "data/raw", "data/vectors", "data/rasters", "gee"):
        (root / folder).mkdir(parents=True)
    cfg = yaml.safe_load((ROOT / "config/project_config.yaml").read_text(encoding="utf-8"))
    cfg["study_area"].update(district="Sentetik", province="Test", sentinel2_image_date="2026-11-20", grid_resolution_m=30,
                             listing_publication_start=None, listing_publication_end=None,
                             listing_collection_start=None, listing_collection_end=None)
    cfg["modeling"].update(spatial_cv_folds=3, search_iterations=1)
    (root / "config/project_config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    shutil.copy(ROOT / "scripts/03_extract_all_features.py", root / "scripts")
    shutil.copy(ROOT / "gee/01_sentinel2_and_rasters.js", root / "gee")
    for folder in ("app", "templates"):
        shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))

    def vector(file, geom, layer=None):
        gpd.GeoDataFrame({"name": ["Sentetik"]}, geometry=[geom], crs=CRS).to_file(
            root / "data/vectors" / file, driver="GPKG", layer=layer,
        )

    boundary = box(WEST, SOUTH, WEST + 900, SOUTH + 900)
    vector("study_area_boundary.gpkg", boundary)
    vector("neighborhoods.gpkg", boundary)
    vector("water_mask.gpkg", box(WEST, SOUTH, WEST + 20, SOUTH + 900))
    road = LineString([(WEST + 20, SOUTH + 50), (WEST + 800, SOUTH + 50)])
    for layer in OSM_LAYERS.values():
        vector("osm_accessibility.gpkg", road if layer == "main_roads" else Point(WEST + 140, SOUTH + 250), layer)
    yy, xx = np.indices((30, 30))
    for i, name in enumerate(("s2_rgb_10m.tif", *RASTER_FILES.values())):
        rgb = i == 0
        dtype = "uint8" if rgb else "float32"
        size, resolution = (90, 10) if rgb else (30, 30)
        rows, cols = np.indices((size, size)) if rgb else (yy, xx)
        with rasterio.open(root / "data/rasters" / name, "w", driver="GTiff", crs=CRS, count=3 if rgb else 1,
                           width=size, height=size, dtype=dtype,
                           transform=from_origin(WEST, SOUTH + 900, resolution, resolution)) as dst:
            for band in range(1, dst.count + 1):
                dst.write((1 + cols + rows + i).astype(dtype), band)

    rng = np.random.default_rng(42)
    transform = Transformer.from_crs(CRS, 4326, always_xy=True)
    x, y = rng.uniform(50, 850, (2, 310))
    lon, lat = transform.transform(x + WEST, y + SOUTH)
    area = rng.integers(200, 900, 310)
    listings = pd.DataFrame({
        "gercek_ilan_no": [f"SENT-{i}" for i in range(310)],
        "url": [f"https://example.invalid/{i}" for i in range(310)],
        "ilan_tarihi": "2026-11-20", "toplama_tarihi": "2026-12-04",
        "imar_durumu": np.where(x > 400, "Konut", "Tarla"), "m2": area,
        "fiyat_tl": area * (1000 + 6 * x + 2 * y), "kaks_emsal": np.where(x > 400, .3, .1),
        "gabari": 6.5, "tapu_durumu": "Müstakil Tapulu", "kimden": "Sahibinden",
        "latitude": lat, "longitude": lon,
    })
    return cfg, transform, listings


def test_synthetic_pipeline():
    with TemporaryDirectory(prefix="cbs-final-qa-") as temp:
        root = Path(temp)
        cfg, transform, listings = prepare_fixture(root)
        input_file = root / "data/raw/fixture.csv"
        listings.iloc[:20].to_csv(input_file, index=False)
        try:
            run_script("01_clean_and_value_points", "run_cleaning", input_file, root)
        except ValueError as exc:
            assert "300" in str(exc)
        else:
            raise AssertionError("300'den az ilan reddedilmelidir.")
        assert not (root / "data/processed").exists()

        listings.to_csv(input_file, index=False)
        run_script("01_clean_and_value_points", "run_cleaning", input_file, root)
        for script, function in (
            ("03_extract_all_features", "run_feature_extraction"),
            ("04_moran_and_lisa_analysis", "run_spatial_autocorrelation"),
            ("05_train_tune_spatial_cv_shap", "run_training_pipeline"),
            ("06_generate_30m_value_maps", "generate_grid_and_maps"),
        ):
            run_script(script, function, root)
        assert run_script("prepare_final", "generate_gee", root, cfg["study_area"]).is_file()
        run_script("prepare_final", "check_raster_exports", list((root / "data/rasters").glob("*.tif")), CRS)
        grid = pd.read_parquet(root / "data/processed/grid_features_30m.parquet")
        assert len(grid) == 870 and abs(grid.price_index.median() - 100) < .03
        assert (root / "data/processed/grid_summary.json").is_file()
        assert (root / "outputs/figures/shap_importance.csv").is_file()
        base = pd.read_csv(root / "data/processed/regression_dataset.csv")
        assert len(base) == 310 and not {"url", "gercek_ilan_no"} & set(base)

        engine = LocalGISEngine(root)
        lon, lat = transform.transform(WEST + 400, SOUTH + 52)
        assert abs(engine.extract_point_features(lat, lon)["dist_road"] - 2) < .05
        upload = pd.DataFrame([dict(m2=100, fiyat_tl=100000, imar_durumu="Konut",
                                    latitude=lat, longitude=lon, url="https://example.invalid")])
        assert validate_and_enrich_upload(upload, engine, [])[1]
        rendered = create_base_map((lat, lon), 12, False, root)
        add_price_index_layer(rendered, grid, root, CRS, 30)
        html = rendered.get_root().render()
        assert "data:image/png;base64" in html and not re.search(r'(?:src|href)="https?://', html)

        registry = json.loads((root / "models/model_registry.json").read_text(encoding="utf-8"))
        model = joblib.load(root / "models/active_model.joblib")
        new = base.iloc[:2].copy()
        new["x"] += 1
        result = retrain_active_model(base, base, new, model, registry, grid, n_splits=3)
        assert result["registry"]["active_version"] == "v1.1"
        assert abs(result["grid"]["price_index"].median() - 100) < .01
        app = AppTest.from_file(str(root / "app/app.py")).run(timeout=90)
        assert not app.exception, [error.value for error in app.exception]
        assert len(app.tabs) == 5
        next(button for button in app.button if button.label == "Emsal/İmar Senaryosunu Çalıştır").click().run(timeout=90)
        assert not app.exception, [error.value for error in app.exception]
        print(f"[PASS] {len(base)} sentetik parsel, {len(grid)} kara hücresi, {len(app.tabs)} web sekmesi ve v1.1")


if __name__ == "__main__":
    test_synthetic_pipeline()
