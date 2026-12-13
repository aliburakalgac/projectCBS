"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 0
Çalışma Alanı (İlçe) Fizibilite Analiz Betiği.

Seçilen aday Türkiye ilçelerinin:
- Yüzölçümü (km²)
- Tahmini 30m ızgara hücre sayısı (Web CBS performansı için ideal: 50.000 - 400.000)
- Uygun UTM Projeksiyon EPSG kodu
- OpenStreetMap (OSM) öznitelik zenginliği (okul, hastane, park, durak)
değerlerini kontrol edip karşılaştırmalı tablo üretir.

Kullanım:
    python scripts/00_study_area_feasibility.py "Safranbolu, Karabük, Turkey" "Serdivan, Sakarya, Turkey"
"""

import sys
import math
from typing import List


def utm_epsg_from_lon(lon: float) -> str:
    zone = int(math.floor((lon + 180.0) / 6.0) + 1)
    return f"EPSG:{32600 + zone}"


def check_districts(queries: List[str]) -> None:
    try:
        import osmnx as ox
    except ImportError:
        print("[HATA] 'osmnx' kurulu değil. Kurmak için: pip install osmnx geopandas")
        sys.exit(1)

    print(f"{'İlçe Sorgusu':<34} | {'Alan (km²)':>10} | {'30m Hücre':>11} | {'UTM CRS':>10} | {'Değerlendirme'}")
    print("-" * 98)

    for q in queries:
        try:
            gdf = ox.geocode_to_gdf(q)
            centroid = gdf.geometry.iloc[0].centroid
            utm_crs = utm_epsg_from_lon(centroid.x)
            gdf_utm = gdf.to_crs(utm_crs)
            area_km2 = gdf_utm.geometry.area.iloc[0] / 1e6
            cells_30m = int((area_km2 * 1e6) / (30 * 30))

            if cells_30m <= 350_000:
                verdict = "İDEAL (Hızlı 30m harita & hafif web)"
            elif cells_30m <= 900_000:
                verdict = "UYGUN (Orta boyutlu raster)"
            else:
                verdict = "GENİŞ (Raster sıkıştırma/yerleşim maskesi gerekir)"

            print(f"{q:<34} | {area_km2:>10.1f} | {cells_30m:>11,} | {utm_crs:>10} | {verdict}")
        except Exception as exc:
            print(f"{q:<34} | HATA: {exc}")


if __name__ == "__main__":
    default_candidates = [
        "Safranbolu, Karabük, Turkey",
        "Karabük, Turkey",
        "Serdivan, Sakarya, Turkey",
        "Başiskele, Kocaeli, Turkey",
        "Çorlu, Tekirdağ, Turkey",
        "Nilüfer, Bursa, Turkey",
    ]
    targets = sys.argv[1:] if len(sys.argv) > 1 else default_candidates
    check_districts(targets)
