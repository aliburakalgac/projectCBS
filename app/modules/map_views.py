"""
Folium Harita Oluşturucu:
  - Çevrimiçi altlık harita İSTEĞE BAĞLIDIR (use_online_basemap=False iken tiles=None
    kullanılır ve yerel ilçe sınırı + mahalleler + ana yollar arka plan olarak çizilir).
  - Açık göstergeli (Branca colormap) Arazi Fiyat Endeksi (Medyan = 100) ve
    Senaryo Değişim Haritası üretir.
"""

from __future__ import annotations

from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path
import re
from typing import Optional, Tuple

import branca.colormap as cm
import folium
import geopandas as gpd
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from rasterio.transform import from_origin
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds


def data_uri(content: bytes, mime: str) -> str:
    return f"data:{mime};base64," + b64encode(content).decode("ascii")


@lru_cache(maxsize=1)
def local_map_assets():
    folder = Path(__file__).resolve().parent.parent / "assets"
    css = (folder / "leaflet.css").read_text(encoding="utf-8")
    css = re.sub(r"url\((images/[^)]+)\)", lambda m: f"url({data_uri((folder / m[1]).read_bytes(), 'image/png')})", css)
    js = [(name, data_uri((folder / path).read_bytes(), "text/javascript"))
          for name, path in (("leaflet", "leaflet.js"), ("jquery", "jquery.min.js"))]
    return js, [("leaflet_css", data_uri(css.encode(), "text/css"))]


def add_legend(m, caption: str, colors: list[str], labels: list[str], *, position: str = "bottom:24px"):
    stops = ", ".join(colors)
    labels_html = " ".join(f"<span>{escape(label)}</span>" for label in labels)
    legend = f"""
    <div style="position:absolute;{position};right:12px;z-index:999;background:white;padding:8px 12px;
                border:1px solid #cbd5e1;border-radius:4px;color:#1e293b;font:12px sans-serif">
       <div>{escape(caption)}</div>
       <div style="height:8px;background:linear-gradient(to right,{stops});margin:5px 0"></div>
       <div style="display:flex;justify-content:space-between;gap:10px">{labels_html}</div>
    </div>"""
    m.get_root().html.add_child(folium.Element(legend))


def create_base_map(
    center: Tuple[float, float],
    zoom: int,
    use_online_basemap: bool,
    root: Path,
) -> folium.Map:
    tiles = "OpenStreetMap" if use_online_basemap else None
    m = folium.Map(location=list(center), zoom_start=zoom, tiles=tiles, control_scale=True)
    m.default_js, m.default_css = local_map_assets()

    # Yerel ilçe sınırı (çevrimdışı modda da yön bulmayı sağlar)
    bnd_path = root / "data" / "vectors" / "study_area_boundary.gpkg"
    if bnd_path.exists():
        bnd = gpd.read_file(bnd_path).to_crs("EPSG:4326")
        left, bottom, right, top = bnd.total_bounds
        m.fit_bounds([(bottom, left), (top, right)])
        folium.GeoJson(
            bnd.__geo_interface__,
            name="Çalışma Alanı Sınırı (Yerel)",
            style_function=lambda _: {
                "fillColor": "#ECEFF1" if not use_online_basemap else "transparent",
                "color": "#1B5E20",
                "weight": 2.5,
                "fillOpacity": 0.45 if not use_online_basemap else 0.0,
            },
        ).add_to(m)

    # Çevrimdışı modda yerel ana yolları da çiz
    if not use_online_basemap:
        osm_path = root / "data" / "vectors" / "osm_accessibility.gpkg"
        if osm_path.exists():
            try:
                roads = gpd.read_file(osm_path, layer="main_roads").to_crs("EPSG:4326")
                if len(roads) > 0:
                    roads["geometry"] = roads.geometry.simplify(0.0002)
                    folium.GeoJson(
                        roads[["geometry"]].__geo_interface__,
                        name="Ana Yollar (Yerel OSM)",
                        style_function=lambda _: {"color": "#78909C", "weight": 1.2, "opacity": 0.75},
                    ).add_to(m)
            except Exception:
                pass

    return m


def add_listings_layer(m: folium.Map, df: pd.DataFrame, highlight_top_n: int = 0, *, predicted: bool = False) -> None:
    if len(df) == 0:
        return

    color_field = "predicted_tl_m2" if predicted else "unit_tl_m2"
    vmin = float(df[color_field].quantile(0.05))
    vmax = float(df[color_field].quantile(0.95))
    if vmax <= vmin:
        vmax = vmin + 1.0
    cmap = cm.LinearColormap(["#2E7D32", "#FDD835", "#D32F2F"], vmin=vmin, vmax=vmax)
    add_legend(m, "Tahmin (TL/m²)" if predicted else "İlan birim fiyatı (TL/m²)",
               ["#2E7D32", "#FDD835", "#D32F2F"], [f"{vmin:,.0f}", f"{vmax:,.0f}"])

    fg = folium.FeatureGroup(name=f"İlan Noktaları (n={len(df)})")
    for idx, (_, row) in enumerate(df.iterrows()):
        val = float(row["unit_tl_m2"])
        pred = float(row.get("predicted_tl_m2", val))
        is_top = highlight_top_n > 0 and idx < highlight_top_n
        popup_html = (
            f"<b>{escape(str(row.get('ilan_no', 'Parsel')))}</b><br/>"
            f"İmar: {escape(str(row.get('imar_durumu', '-')))} | Alan: {row.get('m2', 0):,.0f} m²<br/>"
            f"İstenen: <b>{val:,.0f} TL/m²</b><br/>"
            f"Tahmin: <b>{pred:,.0f} TL/m²</b><br/>"
            f"Durum: {row.get('fair_label', '-')}"
        )
        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=8 if is_top else 5,
            color="#000000" if is_top else cmap(float(row[color_field])),
            weight=2 if is_top else 1,
            fill=True,
            fill_color="#00E676" if is_top else cmap(float(row[color_field])),
            fill_opacity=0.9 if is_top else 0.75,
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(fg)
    fg.add_to(m)


def add_price_index_layer(m: folium.Map, grid_df: pd.DataFrame, root: Path, crs: str, res: int,
                          mode: str = "grid", visible: pd.Series | None = None) -> None:
    colors = ["#1B5E20", "#81C784", "#FFF59D", "#FB8C00", "#B71C1C"]
    cmap = cm.LinearColormap(colors, vmin=50, vmax=200, index=[50, 75, 100, 150, 200])
    add_legend(m, "Arazi fiyat endeksi · Çalışma alanı medyanı 100", colors, ["≤50", "100", "≥200"])
    selected = grid_df if visible is None else grid_df.loc[visible]
    if selected.empty:
        return

    nbhd_path = root / "data" / "vectors" / "neighborhoods.gpkg"
    if mode == "neighborhood" and nbhd_path.exists():
        nbhd = gpd.read_file(nbhd_path).to_crs(crs)
        if not nbhd.empty:
            points = gpd.GeoDataFrame(
                selected[["predicted_tl_m2", "price_index"]].copy(),
                geometry=gpd.points_from_xy(selected.x, selected.y), crs=crs,
            )
            joined = gpd.sjoin(points, nbhd[["geometry"]], predicate="covered_by", how="inner")
            if not joined.empty:
                stats = joined.groupby("index_right").agg(
                    median_tl_m2=("predicted_tl_m2", "median"), price_index=("price_index", "median")
                ).round(2)
                nbhd = nbhd.join(stats, how="inner").to_crs("EPSG:4326")
                if "name" not in nbhd:
                    nbhd["name"] = "Mahalle"
                folium.GeoJson(
                    nbhd.__geo_interface__, name="Mahalle fiyat endeksi",
                    style_function=lambda feat: {
                        "fillColor": cmap(float(feat["properties"]["price_index"])),
                        "color": "#263238", "weight": 1, "fillOpacity": 0.65,
                    },
                    tooltip=folium.GeoJsonTooltip(
                        fields=["name", "median_tl_m2", "price_index"],
                        aliases=["Mahalle", "Medyan TL/m²", "Fiyat endeksi"],
                    ),
                ).add_to(m)
                return

    height, width = int(grid_df.row.max()) + 1, int(grid_df.col.max()) + 1
    west = float((grid_df.x - grid_df.col * res).iloc[0]) - res / 2
    north = float((grid_df.y + grid_df.row * res).iloc[0]) + res / 2
    image = np.full((height, width), np.nan, dtype=np.float32)
    image[selected.row.to_numpy(dtype=int), selected.col.to_numpy(dtype=int)] = selected.price_index
    source_bounds = (west, north - height * res, west + width * res, north)
    transform, w, h = calculate_default_transform(crs, "EPSG:3857", width, height, *source_bounds)
    projected = np.full((h, w), np.nan, dtype=np.float32)
    reproject(
        image, projected, src_crs=crs, dst_crs="EPSG:3857",
        src_transform=from_origin(west, north, res, res), dst_transform=transform,
        src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.nearest,
    )
    normalized = np.interp(projected, [50, 75, 100, 150, 200], [0, .25, .5, .75, 1])
    rgba = LinearSegmentedColormap.from_list("price_index", colors)(normalized)
    rgba[..., 3] = np.where(np.isfinite(projected), .8, 0)
    left, bottom, right, top = transform_bounds(
        "EPSG:3857", "EPSG:4326", transform.c, transform.f + h * transform.e,
        transform.c + w * transform.a, transform.f,
    )
    folium.raster_layers.ImageOverlay(
        rgba, bounds=[[bottom, left], [top, right]],
        name=f"{res} m fiyat endeksi", pixelated=True,
    ).add_to(m)


def add_scenario_delta_layer(m: folium.Map, delta_df: pd.DataFrame, facility_latlon: Optional[Tuple[float, float]] = None) -> None:
    max_abs = max(10.0, float(np.percentile(np.abs(delta_df["delta_pct"]), 95)))
    cmap = cm.LinearColormap(["#1565C0", "#ECEFF1", "#D32F2F"], vmin=-max_abs, vmax=max_abs)
    add_legend(m, "Senaryo değer değişimi (%)", ["#1565C0", "#ECEFF1", "#D32F2F"],
               [f"{-max_abs:.1f}", "0", f"+{max_abs:.1f}"])

    sample = delta_df if len(delta_df) <= 2500 else delta_df.sample(2500, random_state=42)
    fg = folium.FeatureGroup(name="Senaryo Değer Değişimi (Δ %)")
    for _, row in sample.iterrows():
        dp = float(row["delta_pct"])
        clamped = max(-max_abs, min(max_abs, dp))
        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=4,
            color=cmap(clamped),
            fill=True,
            fill_color=cmap(clamped),
            fill_opacity=0.75,
            weight=0,
            tooltip=f"Eski: {row['base_tl_m2']:,.0f} -> Yeni: {row['scenario_tl_m2']:,.0f} TL/m² ({dp:+.1f}%)",
        ).add_to(fg)
    fg.add_to(m)

    if facility_latlon is not None:
        folium.CircleMarker(
            location=[facility_latlon[0], facility_latlon[1]],
            tooltip="Yeni Eklenen Tesis (Senaryo Noktası)",
            radius=8, color="#6A1B9A", fill=True, fill_opacity=0.8,
        ).add_to(m)
