"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 2A
OpenStreetMap (OSM) Yerel Vektör Katmanları İndirici.

Amaç:
Web CBS uygulaması çalışırken hiçbir dış API çağrısı yapmasın diye
çalışma alanının tüm erişilebilirlik ve sınır katmanlarını OpenStreetMap'ten
bir kez indirip ortak UTM projeksiyonunda `data/vectors/` içine .gpkg olarak kaydeder.

İndirilen Katmanlar:
  - study_area_boundary.gpkg (İlçe sınırı)
  - neighborhoods.gpkg       (Mahalle sınırları)
  - osm_accessibility.gpkg   (city_center, main_roads, transit, schools, hospitals, parks, water)
  - water_mask.gpkg          (Deniz / göl / baraj su maskesi)
  - osm_metadata.json        (İndirme tarihi, kaynak, CRS ve detay sayıları)
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

import yaml


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def safe_fetch_features(polygon_wgs84, tags: Dict[str, Any], crs_proj: str):
    import osmnx as ox
    import geopandas as gpd

    try:
        gdf = ox.features_from_polygon(polygon_wgs84, tags=tags)
        if gdf is None or len(gdf) == 0:
            return gpd.GeoDataFrame(columns=["geometry"], geometry="geometry", crs=crs_proj)
        gdf = gdf[["geometry"]].dropna().reset_index(drop=True)
        return gdf.to_crs(crs_proj)
    except ox._errors.InsufficientResponseError:
        print(f"    [BİLGİ] OSM katmanı seçilen alanda boş: {tags}")
        return gpd.GeoDataFrame(columns=["geometry"], geometry="geometry", crs=crs_proj)


def fetch_all_osm_layers(root: Path) -> None:
    import osmnx as ox
    import geopandas as gpd
    from shapely.geometry import Point

    cfg = load_config(root)
    query = cfg["study_area"]["osm_query"]
    if not query:
        raise ValueError("Önce project_config.yaml içindeki OSM çalışma alanı sorgusunu doldurun.")
    crs_geo = cfg["study_area"]["crs_geographic"]
    crs_proj = cfg["study_area"]["crs_projected"]

    vec_dir = root / "data" / "vectors"
    vec_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/4] İlçe sınırı indiriliyor: {query}")
    boundary_wgs84 = ox.geocode_to_gdf(query).to_crs(crs_geo)
    if len(boundary_wgs84) != 1 or not boundary_wgs84.geometry.geom_type.isin(["Polygon", "MultiPolygon"]).all():
        raise ValueError("OSM sonucu tek bir çalışma alanı poligonu olmalıdır.")
    boundary_utm = boundary_wgs84.to_crs(crs_proj)
    boundary_utm.to_file(vec_dir / "study_area_boundary.gpkg", driver="GPKG")

    poly_wgs84 = boundary_wgs84.geometry.iloc[0]
    # Sınır yakınındaki hastane/yol/kıyı kaçmasın diye 2 km tamponlu çekim alanı
    poly_buf_wgs84 = (
        boundary_utm.buffer(2000).to_crs(crs_geo).geometry.iloc[0]
    )

    print("[2/4] Mahalle sınırları indiriliyor...")
    nbhd = gpd.GeoDataFrame(columns=["name", "geometry"], geometry="geometry", crs=crs_proj)
    try:
        nbhd_raw = ox.features_from_polygon(poly_wgs84, tags={"admin_level": ["8", "9", "10"]})
        if {"name", "boundary", "admin_level"}.issubset(nbhd_raw):
            rows = nbhd_raw.geometry.geom_type.isin(["Polygon", "MultiPolygon"])
            rows &= nbhd_raw["boundary"].eq("administrative") & nbhd_raw["name"].notna()
            candidates = nbhd_raw.loc[rows, ["name", "admin_level", "geometry"]].to_crs(crs_proj)
            district = boundary_utm.geometry.iloc[0]
            rows = candidates.representative_point().within(district) & (candidates.area < district.area * .95)
            nbhd = candidates.loc[rows].reset_index(drop=True)
    except ox._errors.InsufficientResponseError:
        print("    [BİLGİ] Mahalle geometrisi bulunamadı. Düzenli ızgara kullanılabilir.")
    nbhd.to_file(vec_dir / "neighborhoods.gpkg", driver="GPKG")
    print(f"    [OK] Mahalle poligon sayısı: {len(nbhd)}")

    print("[3/4] 7 Erişilebilirlik katmanı indiriliyor (OSM)...")
    layer_specs = {
        "main_roads": {"highway": ["motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link"]},
        "transit": {"public_transport": ["platform", "station", "stop_position"], "highway": "bus_stop", "railway": ["station", "halt", "tram_stop", "subway_entrance"]},
        "schools": {"amenity": ["school", "university", "college", "kindergarten"]},
        "hospitals": {"amenity": ["hospital", "clinic", "doctors", "pharmacy"]},
        "parks": {"leisure": ["park", "garden", "nature_reserve", "playground"]},
        "water": {"natural": ["water", "coastline", "bay"], "waterway": ["river", "stream", "canal"]},
    }

    osm_gpkg = vec_dir / "osm_accessibility.gpkg"
    if osm_gpkg.exists():
        osm_gpkg.unlink()

    counts: Dict[str, int] = {}

    # İlçe / Şehir Merkezi noktası (OSM place=town/city/suburb veya sınır merkezi)
    center_gdf = safe_fetch_features(poly_wgs84, {"place": ["city", "town", "suburb"]}, crs_proj)
    if len(center_gdf) == 0:
        center_pt = boundary_utm.geometry.centroid.iloc[0]
        center_gdf = gpd.GeoDataFrame(geometry=[Point(center_pt.x, center_pt.y)], crs=crs_proj)
    else:
        center_gdf["geometry"] = center_gdf.geometry.centroid
    center_gdf.to_file(osm_gpkg, layer="city_center", driver="GPKG")
    counts["city_center"] = len(center_gdf)
    print(f"    - city_center: {len(center_gdf)} detay")

    for layer_name, tags in layer_specs.items():
        gdf_layer = safe_fetch_features(poly_buf_wgs84, tags, crs_proj)
        gdf_layer.to_file(osm_gpkg, layer=layer_name, driver="GPKG")
        counts[layer_name] = len(gdf_layer)
        print(f"    - {layer_name}: {len(gdf_layer)} detay")

    # Su yüzeyi maskesi (30m ızgara tahmini sırasında göl/deniz maskelemesi için)
    water_polys = safe_fetch_features(poly_wgs84, {"natural": ["water", "bay"], "landuse": "reservoir"}, crs_proj)
    water_polys = water_polys[water_polys.geometry.type.isin(["Polygon", "MultiPolygon"])].copy()
    water_polys.to_file(vec_dir / "water_mask.gpkg", driver="GPKG")
    counts["water_mask_polygons"] = len(water_polys)

    # Üst veri (Metadata) belgelemesi
    meta = {
        "source": "OpenStreetMap (via OSMnx / Overpass API)",
        "query": query,
        "download_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "crs_projected": crs_proj,
        "feature_counts": counts,
    }
    with open(vec_dir / "osm_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"[4/4] Tüm yerel OSM katmanları kaydedildi: {vec_dir}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    fetch_all_osm_layers(project_root)
