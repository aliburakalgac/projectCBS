"""
%100 Bağımsız (Offline-First) Yerel CBS Öznitelik Çıkarım Motoru.

Uygulama çalışırken Google Earth Engine, Google Maps veya herhangi bir harici API
çağırmaz. Tüm uzaktan algılama rasterları (data/rasters/*.tif) ve OpenStreetMap
vektörleri (data/vectors/*.gpkg) yerel diskten okunur ve mekânsal indeksle
bir (latitude, longitude) noktası için öznitelik vektörü üretir.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Tuple

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from shapely import STRtree, points
from shapely.geometry import Point


RASTER_FILES = {
    "ndvi_mean": "ndvi_mean_150m.tif",
    "ndbi_mean": "ndbi_mean_150m.tif",
    "mndwi_mean": "mndwi_mean_150m.tif",
    "viirs_light": "viirs_nightlights.tif",
    "elevation": "elevation_30m.tif",
    "slope_deg": "slope_deg_30m.tif",
    "land_cover": "landcover_mode_150m.tif",
    "builtup_ratio": "builtup_ratio_250m.tif",
    "builtup_chg": "builtup_change_2020_2026.tif",
}

OSM_LAYERS = {
    "dist_center": "city_center",
    "dist_road": "main_roads",
    "dist_transit": "transit",
    "dist_school": "schools",
    "dist_hosp": "hospitals",
    "dist_park": "parks",
    "dist_water": "water",
}


def build_distance_index(path: Path, layer: str, crs: str) -> STRtree:
    geometries = gpd.read_file(path, layer=layer).to_crs(crs).geometry
    return STRtree(geometries[geometries.notna() & ~geometries.is_empty].to_numpy())


def nearest_distances(index: STRtree, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    values = np.full(len(xs), np.nan)
    if len(index) and len(xs):
        pairs, distances = index.query_nearest(points(xs, ys), return_distance=True, all_matches=False)
        values[pairs[0]] = distances
    return np.round(values, 2)


def raster_samples(path: Path, xs: np.ndarray, ys: np.ndarray, crs: str) -> np.ndarray:
    with rasterio.open(path) as src:
        if src.crs is None:
            raise ValueError(f"Raster CRS bilgisi eksik: {path.name}")
        transform = Transformer.from_crs(crs, src.crs, always_xy=True)
        rx, ry = map(np.asarray, transform.transform(xs, ys))
        left, bottom, right, top = src.bounds
        valid = (rx >= left) & (rx < right) & (ry > bottom) & (ry <= top)
        values = np.full(len(xs), np.nan)
        if np.count_nonzero(valid) >= 10_000 and src.width * src.height <= 25_000_000:
            # İl ölçeğindeki ızgaralarda aynı raster bandını tek seferde oku.
            rows, cols = rasterio.transform.rowcol(src.transform, rx[valid], ry[valid])
            rows, cols = np.asarray(rows), np.asarray(cols)
            inside = (rows >= 0) & (rows < src.height) & (cols >= 0) & (cols < src.width)
            band = src.read(1, masked=True)
            values[np.flatnonzero(valid)[inside]] = band[rows[inside], cols[inside]].astype(float).filled(np.nan)
        else:
            values[valid] = [
                float(pixel[0]) if not np.ma.is_masked(pixel[0]) else np.nan
                for pixel in src.sample(zip(rx[valid], ry[valid]), masked=True)
            ]
        values[~np.isfinite(values)] = np.nan
        return values


class LocalGISEngine:
    def __init__(self, root: Path, crs_geo: str = "EPSG:4326", crs_proj: str = "EPSG:32636"):
        self.root = root
        self.crs_geo = crs_geo
        self.crs_proj = crs_proj
        self.to_utm = Transformer.from_crs(crs_geo, crs_proj, always_xy=True)
        self.to_wgs = Transformer.from_crs(crs_proj, crs_geo, always_xy=True)

        self.boundary_wgs84 = None
        self.boundary_utm = None
        self.boundary_union_wgs84 = None
        self.water_union_wgs84 = None
        self.osm_trees: Dict[str, STRtree] = {}
        self.available_rasters: Dict[str, Path] = {}

        self._load_local_layers()

    def _load_local_layers(self) -> None:
        vec_dir = self.root / "data" / "vectors"
        raster_dir = self.root / "data" / "rasters"

        bnd_path = vec_dir / "study_area_boundary.gpkg"
        if bnd_path.exists():
            self.boundary_utm = gpd.read_file(bnd_path).to_crs(self.crs_proj)
            self.boundary_wgs84 = self.boundary_utm.to_crs(self.crs_geo)
            self.boundary_union_wgs84 = (
                self.boundary_wgs84.geometry.union_all()
                if hasattr(self.boundary_wgs84.geometry, "union_all")
                else self.boundary_wgs84.geometry.unary_union
            )

        for feat_col, fname in RASTER_FILES.items():
            p = raster_dir / fname
            if p.exists():
                self.available_rasters[feat_col] = p

        water_path = vec_dir / "water_mask.gpkg"
        if water_path.is_file():
            water = gpd.read_file(water_path).to_crs(self.crs_geo)
            self.water_union_wgs84 = water.geometry.union_all()

        osm_gpkg = vec_dir / "osm_accessibility.gpkg"
        if osm_gpkg.exists():
            for feat_col, layer_name in OSM_LAYERS.items():
                try:
                    tree = build_distance_index(osm_gpkg, layer_name, self.crs_proj)
                    if len(tree):
                        self.osm_trees[feat_col] = tree
                except (OSError, ValueError):
                    continue

    def latlon_to_xy(self, lat: float, lon: float) -> Tuple[float, float]:
        x, y = self.to_utm.transform(lon, lat)
        return float(x), float(y)

    def is_inside_study_area(self, lat: float, lon: float) -> bool:
        if self.boundary_union_wgs84 is None:
            return False
        point = Point(lon, lat)
        return bool(self.boundary_union_wgs84.covers(point) and (
            self.water_union_wgs84 is None or not self.water_union_wgs84.intersects(point)
        ))

    def extract_point_features(self, lat: float, lon: float) -> Dict[str, Any]:
        """Tek bir (lat, lon) koordinatı için tüm yerel GEE + OSM özniteliklerini döndürür."""
        x, y = self.latlon_to_xy(lat, lon)
        feats: Dict[str, Any] = {"latitude": round(lat, 6), "longitude": round(lon, 6), "x": round(x, 2), "y": round(y, 2)}

        for col, tif_path in self.available_rasters.items():
            try:
                val = raster_samples(tif_path, np.array([x]), np.array([y]), self.crs_proj)[0]
                feats[col] = round(float(val), 4)
            except (OSError, ValueError):
                feats[col] = np.nan

        for col, tree in self.osm_trees.items():
            feats[col] = float(nearest_distances(tree, np.array([x]), np.array([y]))[0])

        return feats

    def get_map_center(self) -> Tuple[float, float]:
        if self.boundary_union_wgs84 is not None:
            c = self.boundary_union_wgs84.centroid
            return float(c.y), float(c.x)
        return 41.2500, 32.6900
