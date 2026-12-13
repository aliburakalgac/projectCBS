# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

- **Ders:** BSM419 / CME434 Coğrafi Bilgi Sistemleri — Bilgisayar Mühendisliği Bölümü, Karabük Üniversitesi
- **Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**
- **Proje Ekibi:** Öğrenci 1 Ad Soyad (`0000000000`)
- **Çalışma Alanı:** İl geneli / Karabük
- **GitHub:** https://github.com/KULLANICI_ADI/arsa-degerleme-cbs | **Zenodo DOI:** `10.5281/zenodo.XXXXXXX` | **Canlı Sistem:** https://huggingface.co/spaces/KULLANICI_ADI/arsa-degerleme-cbs

---

KARABÜK ÜNIVERSITESI
BILGISAYAR MÜHENDISLIĞI BÖLÜMÜ

BSM419 / CME434 Coğrafi Bilgi Sistemleri — Final Projesi Raporu

Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

Proje Ekibi:
Öğrenci 1 Ad Soyad — Öğrenci No: 0000000000

Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab

Çalışma Alanı: İl geneli / Karabük (Türkiye)
Teslim Tarihi: 2026-12-20

GitHub Deposu: https://github.com/KULLANICI_ADI/arsa-degerleme-cbs
Zenodo DOI: 10.5281/zenodo.XXXXXXX
Canlı Web CBS Uygulaması: https://huggingface.co/spaces/KULLANICI_ADI/arsa-degerleme-cbs

## 1. Giriş, Proje Amacı ve Çalışma Alanı

Bu proje, Karabük / İl geneli çalışma alanında Tarla/Arsa birim değerini (TL/m² ve Arazi Fiyat Endeksi) tahmin etmek amacıyla Coğrafi Bilgi Sistemleri (CBS), uzaktan algılama (Google Earth Engine), OpenStreetMap erişilebilirlik analizi ve makine öğrenmesi yöntemlerini bütünleştiren açık kaynaklı bir Karar Destek Sistemi geliştirmeyi amaçlamaktadır.

Sistem şu dört karar destek kullanımı için tasarlanmıştır. (1) Arazi alıcıları için ±%15 makul fiyat kontrolü (ucuz/makul/pahalı) ve bütçe-imar bazlı fırsat tespiti; (2) Değerleme uzmanları için SHAP açıklamalı karşılaştırmalı emsal desteği; (3) Belediyeler ve vergilendirme birimleri için çalışma alanı medyanı = 100 olacak şekilde 60 m ızgarada Arazi Fiyat Endeksi haritaları; (4) Kamulaştırma ve kentsel planlama için emsal değişikliği veya yeni metro/park yatırımlarının değer etkisini ölçen etkileşimli senaryo analizi.

Sentinel-2 RGB Görüntü Tarihi: 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | İlan Toplama Tarihleri: 2026-12-05 – 2026-12-13 | Projeksiyon Sistemi: EPSG:32636 (UTM) ve EPSG:4326 (WGS84).

Şekil 1: Çalışma alanının güncel Sentinel-2 RGB görüntüsü ve toplanan satılık arsa ilan konumları.

## 2. Veri Kaynakları, Ön İşleme ve Öznitelik Mühendisliği

Çalışma protokolü, ilanların kamuya açık sitelerden elle toplanmasını ve parsel merkezlerinin doğrulanmasını öngörür. Satıcı adı ve telefon kaydedilmez. İlanın teklif fiyatı alana bölünerek TL/m² hedefi hesaplanır. Gerçek ilan numarası ve bağlantı özel ekte tutulur.

Hedonik fiyatlama yaklaşımı (Rosen, 1974), imar, erişilebilirlik ve çevresel konum özelliklerinin teklif fiyatıyla ilişkisini incelemek için temel sağlar. GEE katmanları ve OSM geometrileri yerel olarak örneklenir. Veri sözlüğü kaynakları, tarihleri, birimleri ve doğal çözünürlük ile çıktı çözünürlüğü ayrımını gösterir.

Analiz 362 geçerli ilanı içerir. İlan yayın aralığı 2026-11-07 ile 2026-12-13 arasındadır. Örnek medyan ilan birim fiyatı 1,260 TL/m²’dir.

## 3. Mekânsal Özilişki Analizi (Global Moran's I ve LISA)

KNN (k=8, row-standardized) ile 362 ilan için Global Moran I = 0.2072, z = 9.4223, permütasyon p = 0.001. Sonuç, benzer birim fiyatların mekânsal kümelenmesiyle uyumludur.

LISA küme sayıları. Anlamsız (p ≥ 0.05) 211, Düşük-Düşük (LL) 93, Yüksek-Yüksek (HH) 38, Düşük-Yüksek (LH) 19, Yüksek-Düşük (HL) 1.

Şekil 2: Global Moran's I saçılım grafiği.

Şekil 3: LISA (Local Indicators of Spatial Association) küme haritası (p < 0.05).

## 4. Makine Öğrenmesi Modelleri, Mekânsal Blok CV ve SHAP

Değerlendirme, Random Forest, XGBoost ve LightGBM için 5 dış mekânsal blok kullanır. Varsayılan ve ayarlanmış modeller doğrudan ve log1p hedefleriyle karşılaştırılır. Hiperparametreler iç mekânsal katlarda seçilir. R², RMSE ve MAE, dış blok tahminlerinin TL/m² ölçeğine dönüştürülmesiyle hesaplanır.

En düşük dış blok RMSE’si Random Forest (Ayarlanmış, Doğrudan) için 4,382.90 TL/m², R² ise 0.1893 oldu.

Şekil 4: Mekânsal (Blok) Çapraz Doğrulama coğrafi kümeleri.

Ortalama mutlak SHAP’a göre öne çıkan model girdileri viirs_light, builtup_ratio, m2.

Şekil 5: En iyi modelin SHAP öznitelik etki dağılımı (Beeswarm).

Şekil 6: En iyi modelin SHAP ortalama mutlak önem sıralaması.

Şekil 7: En etkili 3 öznitelik için SHAP bağımlılık grafikleri.

Şekil 8: Örnek parsel için SHAP şelale (waterfall) açıklaması.

## 5. Arazi Değeri (TL/m²) ve Fiyat Endeksi Haritalama

Haritalama, en düşük mekânsal CV RMSE’sini veren modeli su yüzeyleri maskelenmiş düzenli ızgaraya uygular. Parsel nitelikleri sabit bir referans profilinden alınır. Endeks, her hücre tahmininin çalışma alanı medyan tahminine oranının 100 ile çarpılmasıyla hesaplanır.

60 m çözünürlükte 1,120,352 kara hücresinin medyan tahmini 728 TL/m²’dir. Referans profil imar_durumu Konut, m2 2232.5, kaks_emsal 0.3, gabari 6.5, tapu_durumu Müstakil Tapulu, kimden Emlak Ofisinden.

Şekil 9: 60 m çözünürlüklü tahmini arazi değeri ısı haritası (TL/m²).

Şekil 10: Arazi Fiyat Endeksi haritası (Çalışma alanı medyanı = 100).

## 6. Karar Destek Sistemi Tasarımı (Web CBS Uygulaması)

Streamlit ve Folium tabanlı Web CBS uygulaması tamamen bağımsız (offline-first) yerel arka uç mimarisiyle geliştirilmiştir. Çalışma anında Google Earth Engine veya Google Maps API çağrısı yapılmaz; tüm GeoTIFF raster ve GeoPackage vektör katmanları sunucuda yerel olarak saklanır. Çevrimiçi altlık harita yalnızca isteğe bağlı bir katman olarak eklenmiştir ve kapatıldığında uygulama yerel sınır ve yol katmanlarıyla çalışmaya devam eder.

Uygulama; harita tıklama ile anlık yerel değer tahmini, ±%15 makul fiyat kontrolü, bütçe/alan/imar araması, imar ve değer sınıfı filtreleme, emsal ve yeni metro/park senaryo simülasyonu, Medyan=100 Fiyat Endeksi haritası, sütun ve ilçe sınırı doğrulamalı CSV/GeoJSON yükleme, canlı model yeniden eğitme (sürüm/tarih ve öncesi-sonrası doğruluk karşılaştırmalı) ve CSV/GeoJSON sonuç indirme işlevlerinin tamamını sunmaktadır.

Bulgular ilan tekliflerine dayanır. Gerçek satışlar, eksik ilan ayrıntıları ve hangi ilanların kesin parsel konumu sunduğu sonuçların yorumunu sınırlar. Emsal ve altyapı senaryoları model duyarlılığını gösterir ve nedensel etki ölçümü olarak yorumlanamaz.

Yasal Uyarı: Bu sistemden üretilen arsa değer tahminleri ve fiyat endeksleri yalnızca akademik karar destek ve yol gösterme amaçlıdır; SPK lisanslı bir gayrimenkul değerleme uzmanının resmî ekspertiz raporu yerine geçmez.

## 7. Kaynakça ve Özel Rapor Eki

• Rosen, S. (1974). Hedonic prices and implicit markets: Product differentiation in pure competition. Journal of Political Economy, 82(1), 34–55.
• Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5–32.
• Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. ACM SIGKDD.
• Ke, G., et al. (2017). LightGBM: A highly efficient gradient boosting decision tree. NeurIPS.
• Lundberg, S. M., & Lee, S. I. (2017). A unified approach to interpreting model predictions (SHAP). NeurIPS.
• Anselin, L. (1995). Local Indicators of Spatial Association—LISA. Geographical Analysis, 27(2), 93–115.
• Gorelick, N., et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. Remote Sensing of Environment.

Özel ek, anonim parsel kimliğiyle gerçek ilan numarası ve bağlantıyı eşleştirir. Bu dosya danışmana özel olarak teslim edilir.


---

# Veri Sözlüğü (`data_dictionary.md`)

> **Proje:** Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi  
> **Ders / Danışman:** BSM419 / CME434 — Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab  
> **Çalışma Alanı:** İl geneli / Karabük  
> **Projeksiyon Sistemleri:** Coğrafi `EPSG:4326` (WGS84) ve Projeksiyonlu `EPSG:32636` (UTM Metre)

| Sütun Adı (`.csv`/`.gpkg`) | `.shp` Kısa Adı | Tip | Birim | Kaynak | Tarih | Çözünürlük |
|---|---|---|---|---|---|---|
| `ilan_no` | `ilan_no` | Metin | Anonim ID | Türetilmiş (`PARSEL_0001`..) | 2026-12-13 | Parsel |
| `ilan_tarihi` | `ilan_trh` | Tarih | YYYY-AA-GG | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `latitude` | `latitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | 2026-12-13 | Parsel |
| `longitude` | `longitude` | Sayısal | Derece (°) | WGS84 (`EPSG:4326`) Parsel Merkezi | 2026-12-13 | Parsel |
| `x` | `x` | Sayısal | Metre (m) | `EPSG:32636` Doğu (Easting) | 2026-12-13 | Parsel |
| `y` | `y` | Sayısal | Metre (m) | `EPSG:32636` Kuzey (Northing) | 2026-12-13 | Parsel |
| `fiyat_tl` | `fiyat_tl` | Sayısal | TL | Emlak İlanları (Model Girdisi DEĞİL) | Son ~2 ay | Parsel |
| `unit_tl_m2` | `unit_m2` | Sayısal | **TL/m² (HEDEF)** | `Fiyat / m²` | Son ~2 ay | Parsel |
| `imar_durumu` | `imar_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `m2` | `alan_m2` | Sayısal | m² | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `kaks_emsal` | `emsal` | Sayısal | Oran | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `gabari` | `gabari` | Sayısal | Metre (m) | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `tapu_durumu` | `tapu_drm` | Kategorik | Sınıf | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `kimden` | `kimden` | Kategorik | Sınıf | Emlak İlanları (Manuel) | Son ~2 ay | Parsel |
| `ndvi_mean` | `ndvi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 10m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `ndbi_mean` | `ndbi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `mndwi_mean` | `mndwi_m` | Sayısal | indeks (-1..1) | GEE COPERNICUS/S2_SR_HARMONIZED, 20m (150m ort.) | 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | 30 m çıktı (UTM) |
| `viirs_light` | `viirs_m` | Sayısal | nW/cm²/sr | GEE NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG, ~463m | 2025-01 – 2026-10 | 30 m çıktı (UTM) |
| `elevation` | `elev_m` | Sayısal | metre (m) | GEE COPERNICUS/DEM/GLO30, 30m | Copernicus GLO-30, 2011–2015 kaynak ölçümleri | 30 m çıktı (UTM) |
| `slope_deg` | `slope_d` | Sayısal | derece (°) | GEE Copernicus GLO-30 DEM Türevi, 30m | DEM ile aynı | 30 m çıktı (UTM) |
| `land_cover` | `land_cov` | Sayısal | sınıf kodu | GEE ESA/WorldCover/v200/2021, 10m (150m mod) | 2021 | 30 m çıktı (UTM) |
| `builtup_ratio` | `built_rt` | Sayısal | oran (0..1) | GEE ESA/WorldCover/v200 Sınıf 50, 10m (250m ort.) | 2021 | 30 m çıktı (UTM) |
| `builtup_chg` | `built_ch` | Sayısal | olasılık farkı | GEE GOOGLE/DYNAMICWORLD/V1 (2025-26 vs 2020), 10m | 2020 ve 2025-06 – 2026-10 | 30 m çıktı (UTM) |
| `dist_center` | `d_center` | Sayısal | Metre (m) | OpenStreetMap (İlçe/şehir merkezine Öklid uzaklığı (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_road` | `d_road` | Sayısal | Metre (m) | OpenStreetMap (En yakın ana yola uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_transit` | `d_trans` | Sayısal | Metre (m) | OpenStreetMap (En yakın toplu taşıma durağı/istasyonuna uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_school` | `d_school` | Sayısal | Metre (m) | OpenStreetMap (En yakın okula uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_hosp` | `d_hosp` | Sayısal | Metre (m) | OpenStreetMap (En yakın hastane/sağlık tesisine uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_park` | `d_park` | Sayısal | Metre (m) | OpenStreetMap (En yakın park/yeşil alana uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |
| `dist_water` | `d_water` | Sayısal | Metre (m) | OpenStreetMap (En yakın kıyı/göl/nehre uzaklık (m)) | 2026-12-13 22:31 | Vektör (`EPSG:32636`) |


## Model Karşılaştırma Tablosu

| Model | Ayarlama | Hedef | R2_SpatialCV | RMSE_TL_m2 | MAE_TL_m2 |
| --- | --- | --- | --- | --- | --- |
| Random Forest | Ayarlanmış | Doğrudan | 0.1893 | 4382.9 | 1916.63 |
| Random Forest | Varsayılan | Doğrudan | 0.1858 | 4392.32 | 1909.67 |
| XGBoost | Ayarlanmış | Doğrudan | 0.1705 | 4433.34 | 1941.09 |
| Random Forest | Varsayılan | log1p | 0.1153 | 4578.59 | 1867.3 |
| LightGBM | Ayarlanmış | log1p | 0.1116 | 4588.08 | 1848.22 |
| LightGBM | Ayarlanmış | Doğrudan | 0.1071 | 4599.73 | 2092.84 |
| Random Forest | Ayarlanmış | log1p | 0.1034 | 4609.29 | 1879.8 |
| XGBoost | Ayarlanmış | log1p | 0.0889 | 4646.38 | 1901.98 |
| LightGBM | Varsayılan | log1p | 0.085 | 4656.4 | 1900.13 |
| LightGBM | Varsayılan | Doğrudan | 0.0771 | 4676.51 | 2223.12 |
| XGBoost | Varsayılan | Doğrudan | 0.0747 | 4682.46 | 2043.13 |
| XGBoost | Varsayılan | log1p | 0.0714 | 4690.85 | 1971.06 |
