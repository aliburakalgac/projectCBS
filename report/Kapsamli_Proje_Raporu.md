# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

- **Ders:** BSM419 / CME434 Coğrafi Bilgi Sistemleri — Bilgisayar Mühendisliği Bölümü, Karabük Üniversitesi
- **Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**
- **Proje Ekibi:** Ali Burak ALGAÇ (`2110206022`)
- **Çalışma Alanı:** İl geneli / Karabük
- **GitHub:** https://github.com/aliburakalgac/projectCBS | **Zenodo DOI:** 10.5281/zenodo.25208405 | **Canlı Sistem:** https://aliburakalgac-projectcbs-appapp-p5s9no.streamlit.app/

---

KARABÜK ÜNİVERSİTESİ
BİLGİSAYAR MÜHENDİSLİĞİ BÖLÜMÜ

BSM419 / CME434 Coğrafi Bilgi Sistemleri — Final Projesi Raporu

Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

Proje Ekibi:
Ali Burak ALGAÇ — Öğrenci No: 2110206022

Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab

Çalışma Alanı: İl geneli / Karabük (Türkiye)
Teslim Tarihi: 2026-12-20

GitHub Deposu: https://github.com/aliburakalgac/projectCBS
Zenodo DOI: 10.5281/zenodo.25208405
Canlı Web CBS Uygulaması: https://aliburakalgac-projectcbs-appapp-p5s9no.streamlit.app/

## 1. Giriş, Proje Amacı ve Çalışma Alanı

Bu proje, Karabük / İl geneli çalışma alanında Tarla/Arsa birim değerini (TL/m² ve Arazi Fiyat Endeksi) tahmin etmek amacıyla Coğrafi Bilgi Sistemleri (CBS), uzaktan algılama (Google Earth Engine), OpenStreetMap erişilebilirlik analizi ve makine öğrenmesi yöntemlerini bütünleştiren açık kaynaklı bir Karar Destek Sistemi geliştirmeyi amaçlamaktadır.

Sistem şu dört karar destek kullanımı için tasarlanmıştır. (1) Arazi alıcıları için ±%15 makul fiyat kontrolü (ucuz/makul/pahalı) ve bütçe-imar bazlı fırsat tespiti; (2) Değerleme uzmanları için SHAP açıklamalı karşılaştırmalı emsal desteği; (3) Belediyeler ve vergilendirme birimleri için çalışma alanı medyanı = 100 olacak şekilde 60 m ızgarada Arazi Fiyat Endeksi haritaları; (4) Kamulaştırma ve kentsel planlama için emsal değişikliği veya yeni metro/park yatırımlarının değer etkisini ölçen etkileşimli senaryo analizi.

Sentinel-2 RGB Görüntü Tarihi: 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | İlan Toplama Tarihleri: 2026-12-05 – 2026-12-13 | Projeksiyon Sistemi: EPSG:32636 (UTM) ve EPSG:4326 (WGS84).

Şekil 1: Çalışma alanının güncel Sentinel-2 RGB görüntüsü ve toplanan satılık arsa ilan konumları.

## 2. Veri Kaynakları, Ön İşleme ve Öznitelik Mühendisliği

Çalışma protokolü, ilanların kamuya açık sitelerden elle toplanmasını ve parsel merkezlerinin doğrulanmasını öngörür. Satıcı adı ve telefon kaydedilmez. İlanın teklif fiyatı alana bölünerek TL/m² hedefi hesaplanır. Gerçek ilan numarası ve bağlantı özel ekte tutulur.

Hedonik fiyatlama yaklaşımı (Rosen, 1974), imar, erişilebilirlik ve çevresel konum özelliklerinin teklif fiyatıyla ilişkisini incelemek için temel sağlar. GEE katmanları ve OSM geometrileri yerel olarak örneklenir. Veri sözlüğü kaynakları, tarihleri, birimleri ve doğal çözünürlük ile çıktı çözünürlüğü ayrımını gösterir.

Temizliğe 383 aday ilan girdi. Geçerlilik kontrollerinde 14 kayıt elendi. Tekrarlanan ilan veya çakışan parsel kontrolleri 4 kaydı, çalışma alanı sınırı ve su maskesi kontrolü ise 3 kaydı çıkardı. Analiz veri setinde 362 kayıt kaldı.

Analiz 362 geçerli ilanı içerir. İlan yayın aralığı 2026-11-07 ile 2026-12-13 arasındadır. Örnek medyan ilan birim fiyatı 1,260 TL/m²’dir.

Emsal 326 ilanda (%90.1), gabari 339 ilanda (%93.6) eksikti. Yayımlanan tabloda bu değerler boş bırakıldı. Modelde sayısal boşluklar ilgili eğitim bölümünün medyanı ile dolduruldu. Bu iki değişkendeki düşük gözlem oranı, özellikle emsal senaryolarının yorumunu sınırlar.

### Özniteliklerin seçilme gerekçeleri

Aşağıdaki gerekçeler modelin aday girdilerini açıklar. Literatürdeki ilişkilerden Karabük için bir etki yönü varsayılmadı. Erişilebilirlik ölçüleri metre cinsinden kuş uçuşu uzaklıktır. Her girdinin kaynağı, gözlem tarihi ve çözünürlüğü GitHub deposundaki data/processed/data_dictionary.md dosyasında yer alır.

| Öznitelik | Seçilme gerekçesi |
|---|---|
| `imar_durumu` | İzin verilen kullanım türü, parselin geliştirme seçeneklerini belirler (Gluszak ve Zygmunt, 2018). |
| `m2` | Parsel büyüklüğü kullanım seçenekleri, toplam yatırım ve alıcı kitlesi üzerinden birim fiyatla ilişkilendirilebilir (Ritter vd., 2020). |
| `kaks_emsal` | Arsaya oranla yapılabilecek kat alanını gösterir ve geliştirme kapasitesini temsil eder (Gluszak ve Zygmunt, 2018). |
| `gabari` | Yapı yüksekliği sınırını temsil eder. Aynı emsal değerinde bile uygulanabilir kat düzeni değişebilir. |
| `tapu_durumu` | İlanda beyan edilen mülkiyet biçimi, devrin nasıl yapılabileceği ve parselin kullanım esnekliği için bir göstergedir. |
| `kimden` | İlanın sahibinden veya aracıdan geldiğini gösterir. Teklif fiyatlarındaki pazarlama kanalı farkını denetlemek için kullanıldı. |
| `ndvi_mean` | 150 m çevrede bitki örtüsü yoğunluğunu ölçer. Yeşillik, çevresel niteliği temsil eder (Gibbons vd., 2014). |
| `ndbi_mean` | 150 m çevrede yapılaşmış yüzeylere duyarlı spektral göstergedir. Mevcut yerleşim dokusunu temsil eder. |
| `mndwi_mean` | 150 m çevrede açık su yüzeylerine duyarlı spektral göstergedir. Su çevresinin yerel payı hakkında bilgi sağlar (Gibbons vd., 2014). |
| `viirs_light` | Gece aydınlatması, yerleşim ve ekonomik faaliyet yoğunluğu için dolaylı bir göstergedir (Henderson vd., 2012). |
| `elevation` | Rakım, topoğrafik konumu ve erişim ya da altyapı koşullarında görülebilecek farklılıkları temsil eder. |
| `slope_deg` | Eğim, yapılaşma ve arazi hazırlığı için konumdan konuma değişen zorlukları temsil eder (Huang ve Hewings, 2021). |
| `land_cover` | 150 m çevrede baskın örtü türü, yerleşim, tarım ve bitki örtüsü gibi farklı çevreleri ayırt eder. |
| `builtup_ratio` | 250 m çevrede yapılaşmış alanın payı, parselin yerleşim içindeki konumunu ve mevcut kentsel dokuyu temsil eder. |
| `builtup_chg` | 2020 ve yakın dönem arasındaki yapılaşma olasılığı farkı, yakın çevredeki gelişim değişimini temsil eder. |
| `dist_center` | En yakın belirlenmiş merkeze uzaklık, iş ve hizmet yoğunlaşmasına erişimin yaklaşık göstergesidir (Ritter vd., 2020). |
| `dist_road` | Ana yola uzaklık karayolu erişimini temsil eder. Çok yakın konumlarda trafik ve gürültü de etkili olabilir. |
| `dist_transit` | Toplu taşıma durağına veya istasyonuna uzaklık, araçsız erişim imkânını temsil eder (Higgins ve Kanaroglou, 2016). |
| `dist_school` | En yakın okula uzaklık, eğitim hizmetine erişimi ve konut kullanımına uygunlukla ilgili çevre koşullarını temsil eder. |
| `dist_hosp` | En yakın sağlık tesisine uzaklık, temel sağlık hizmetine erişimin yaklaşık göstergesidir. |
| `dist_park` | Parka uzaklık, rekreasyon amaçlı yeşil alana erişimi temsil eder (Gibbons vd., 2014). |
| `dist_water` | Su kütlesine uzaklık, su kenarındaki çevresel olanaklara yakınlığı temsil eder. Ölçüm taşkın riskini doğrudan hesaplamaz (Gibbons vd., 2014). |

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
• Gluszak, M. ve Zygmunt, R. (2018). Development density, administrative decisions, and land values. Land Use Policy, 70, 153–161. https://doi.org/10.1016/j.landusepol.2017.10.036
• Ritter, M., Hüttel, S., Odening, M. ve Seifert, S. (2020). Revisiting the relationship between land price and parcel size in agriculture. Land Use Policy, 97, 104771. https://doi.org/10.1016/j.landusepol.2020.104771
• Gibbons, S., Mourato, S. ve Resende, G. M. (2014). The amenity value of English nature. Environmental and Resource Economics, 57, 175–196. https://doi.org/10.1007/s10640-013-9664-9
• Henderson, J. V., Storeygard, A. ve Weil, D. N. (2012). Measuring economic growth from outer space. American Economic Review, 102(2), 994–1028. https://doi.org/10.1257/aer.102.2.994
• Huang, Y. ve Hewings, G. (2021). More reliable land price index: Is there a slope effect? Land, 10(3), 261. https://doi.org/10.3390/land10030261
• Higgins, C. D. ve Kanaroglou, P. S. (2016). Forty years of modelling rapid transit’s land value uplift in North America. Transport Reviews, 36(5), 610–634. https://doi.org/10.1080/01441647.2016.1174748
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
