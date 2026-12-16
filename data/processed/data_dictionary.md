# Veri Sözlüğü (`data_dictionary.md`)

> **Proje:** Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi  
> **Ders / Danışman:** BSM419 / CME434 — Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab  
> **Çalışma Alanı:** İl geneli / Karabük  
> **Projeksiyon Sistemleri:** Coğrafi `EPSG:4326` (WGS84) ve Projeksiyonlu `EPSG:32636` (UTM Metre)

| Sütun Adı (`.csv`/`.gpkg`) | `.shp` Kısa Adı | Tip | Birim | Kaynak | Tarih | Çözünürlük |
|---|---|---|---|---|---|---|
| `ilan_no` | `ilan_no` | Metin | Anonim ID | Türetilmiş (`PARSEL_0001`..) | 2026-12-13 | Parsel |
| `ilan_tarihi` | `ilan_trh` | Tarih | YYYY-AA-GG | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `latitude` | `latitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | 2026-12-13 | Parsel |
| `longitude` | `longitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | 2026-12-13 | Parsel |
| `x` | `x` | Sayısal | Metre (m) | `EPSG:32636` Doğu (Easting) | 2026-12-13 | Parsel |
| `y` | `y` | Sayısal | Metre (m) | `EPSG:32636` Kuzey (Northing) | 2026-12-13 | Parsel |
| `fiyat_tl` | `fiyat_tl` | Sayısal | TL | Emlak İlanları (Model Girdisi DEĞİL) | 2026-11-07 – 2026-12-13 | Parsel |
| `unit_tl_m2` | `unit_m2` | Sayısal | **TL/m² (HEDEF)** | `Fiyat / m²` | 2026-11-07 – 2026-12-13 | Parsel |
| `imar_durumu` | `imar_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `m2` | `alan_m2` | Sayısal | m² | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `kaks_emsal` | `emsal` | Sayısal | Oran | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `gabari` | `gabari` | Sayısal | Metre (m) | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `tapu_durumu` | `tapu_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `kimden` | `kimden` | Kategorik | Sınıf | Emlak İlanları (Manuel) | 2026-11-07 – 2026-12-13 | Parsel |
| `ndvi_mean` | `ndvi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 10m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `ndbi_mean` | `ndbi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `mndwi_mean` | `mndwi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `viirs_light` | `viirs_m` | Sayısal | nW/cm²/sr | GEE NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG, ~463m (dönem medyanı, yerel piksel) | 2025-01 – 2026-10 | 30 m çıktı (UTM) |
| `elevation` | `elev_m` | Sayısal | metre (m) | GEE COPERNICUS/DEM/GLO30, 30m (yerel piksel) | Copernicus GLO-30, 2011–2015 kaynak ölçümleri | 30 m çıktı (UTM) |
| `slope_deg` | `slope_d` | Sayısal | derece (°) | GEE Copernicus GLO-30 DEM Türevi, 30m (yerel piksel) | DEM ile aynı | 30 m çıktı (UTM) |
| `land_cover` | `land_cov` | Sayısal | sınıf kodu | GEE ESA/WorldCover/v200/2021, 10m (150m mod) | 2021 | 30 m çıktı (UTM) |
| `builtup_ratio` | `built_rt` | Sayısal | oran (0..1) | GEE ESA/WorldCover/v200 Sınıf 50, 10m (250m ort.) | 2021 | 30 m çıktı (UTM) |
| `builtup_chg` | `built_ch` | Sayısal | olasılık farkı | GEE GOOGLE/DYNAMICWORLD/V1 (2025-26 vs 2020), 10m (250m ort.) | 2020 ve 2025-06 – 2026-10 | 30 m çıktı (UTM) |
| `dist_center` | `d_center` | Sayısal | Metre (m) | OpenStreetMap (İlçe/şehir merkezine Öklid uzaklığı (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_road` | `d_road` | Sayısal | Metre (m) | OpenStreetMap (En yakın ana yola uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_transit` | `d_trans` | Sayısal | Metre (m) | OpenStreetMap (En yakın toplu taşıma durağı/istasyonuna uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_school` | `d_school` | Sayısal | Metre (m) | OpenStreetMap (En yakın okula uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_hosp` | `d_hosp` | Sayısal | Metre (m) | OpenStreetMap (En yakın hastane/sağlık tesisine uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_park` | `d_park` | Sayısal | Metre (m) | OpenStreetMap (En yakın park/yeşil alana uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_water` | `d_water` | Sayısal | Metre (m) | OpenStreetMap (En yakın kıyı/göl/nehre uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
