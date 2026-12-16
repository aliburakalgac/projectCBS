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

Sistem şu dört karar destek kullanımı için tasarlanmıştır: (1) Arazi alıcıları için ±%15 makul fiyat kontrolü (Ucuz / Makul / Pahalı) ve bütçe-imar bazlı fırsat tespiti; (2) Değerleme uzmanları için SHAP açıklamalı karşılaştırmalı emsal desteği; (3) Belediyeler ve vergilendirme birimleri için çalışma alanı medyanı = 100 olacak şekilde 60 m ızgarada Arazi Fiyat Endeksi haritaları; (4) Kamulaştırma ve kentsel planlama için emsal değişikliği veya yeni metro/park yatırımlarının değer etkisini ölçen etkileşimli senaryo analizi.

Sentinel-2 RGB Görüntü Tarihi: 2026-06-02 – 2026-10-25 (112 sahne, medyan kompozit) | İlan Yayın Aralığı: 2026-11-07 – 2026-12-13 | İlan Toplama Tarihleri: 2026-12-05 – 2026-12-13 | Projeksiyon Sistemi: EPSG:32636 (UTM Metre) ve EPSG:4326 (WGS84).

Şekil 1: Çalışma alanının güncel Sentinel-2 RGB görüntüsü ve toplanan satılık arsa ilan konumları.

## 2. Veri Kaynakları, Ön İşleme ve Öznitelik Mühendisliği

Çalışma protokolü, ilanların kamuya açık emlak sitelerinden kullanım koşullarına uyularak elle toplanmasını ve parsel merkezlerinin WGS84 (EPSG:4326) koordinatlarıyla doğrulanmasını öngörür. Satıcı adı ve telefon numarası kesinlikle kaydedilmez. İlanın istenen toplam fiyatı parsel alanına bölünerek birim değer hedefi (unit_tl_m2 = Fiyat / m²) hesaplanır. Gerçek ilan numarası ve URL bilgisi açık depoda değil, yalnızca danışmana sunulan özel rapor ekinde tutulur.

Hedonik fiyatlama yaklaşımı (Rosen, 1974), parsel nitelikleri, erişilebilirlik ve çevresel konum özelliklerinin arazi birim fiyatıyla ilişkisini modellemek için kuramsal temel oluşturur. Uzaktan algılama katmanları Google Earth Engine üzerinden ortak 30 m UTM (EPSG:32636) ızgarasına dışa aktarılmıştır: Sentinel-2 spektral indeksleri (NDVI, NDBI, MNDWI) ve ESA WorldCover arazi örtüsü 150 m dairesel komşuluk ortalaması/modu ile; yapılaşmış alan payı ve Dynamic World yapılaşma değişimi 250 m komşuluk ortalamasıyla hesaplanmıştır. Doğal çözünürlüğü ~463 m olan VIIRS gece ışıkları dönem medyanı ile 30 m Copernicus DEM yükseklik ve eğim katmanları hizalı yerel piksel değerinden örneklenmiştir.

OpenStreetMap erişilebilirlik ve su katmanları 2026-12-13 22:31 tarihinde Overpass API / OSMnx üzerinden çalışma alanı ve çevresindeki 2 km tampon içinde indirilerek EPSG:32636 sistemine dönüştürülmüştür (merkez: 68, ana yol: 473, toplu taşıma: 54, okul: 51, hastane: 53, park: 68, su geometrisi: 230, su maskesi poligonu: 31).

Veri temizliği sürecine 383 ham aday ilan girmiştir. Zorunlu alan/format geçerlilik kontrollerinde 14 kayıt, tekrarlanan ilan veya çakışan koordinat denetiminde 4 kayıt, çalışma alanı sınırı ve su maskesi denetiminde ise 3 kayıt elenmiştir. Analiz veri setinde 362 geçerli ilan kalmıştır (yönerge alt sınırı: 300).

Analiz veri setindeki 362 ilanın yayın aralığı 2026-11-07 ile 2026-12-13 arasındadır. İmar dağılımı: Tarla (176), Konut (56), Bağ-Bahçe (49), Diğer (35), Villa (26), Ticari (9), Konut+Ticari (8), Sanayi (3). Birim fiyatlar 58 TL/m² ile 63,224 TL/m² arasında değişmekte olup çeyrekler arası aralık 638 – 2,763 TL/m², medyan birim fiyat 1,260 TL/m² ve ortalama 2,853 TL/m²’dir.

Modelde toplam 22 öznitelik (6 ilan, 9 GEE uzaktan algılama, 7 OSM erişilebilirlik) kullanılmıştır. İlanlarda çoğu zaman belirtilmeyen emsal 326 kayıtta (%90.1) ve gabari 339 kayıtta (%93.6) eksiktir; buna rağmen her tekil parselde en az 20 dolu öznitelik mevcuttur (yönerge alt sınırı: 15). Yayımlanan tablolarda eksik değerler uydurulmadan boş bırakılmış, model boru hattında sayısal boşluklar ilgili eğitim katının medyanı ile doldurulmuştur.

### 2.1. Özniteliklerin Literatüre Dayalı Seçilme Gerekçeleri

Aşağıdaki tablo, modelde kullanılan 22 özniteliğin literatüre dayalı seçilme gerekçelerini özetler. Erişilebilirlik ölçüleri metre cinsinden Öklid (kuş uçuşu) uzaklığıdır.

| Öznitelik | Seçilme Gerekçesi |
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

### 2.2. Veri Sözlüğü (Kaynak, Tarih, Birim ve Çözünürlük)

Regresyon veri seti (regression_dataset.csv), GeoPackage (value_points.gpkg) ve ESRI Shapefile (value_points.shp) dosyalarındaki tüm sütunların kısa adları, birimleri, kaynakları, gözlem tarihleri ve çözünürlükleri aşağıda belgelenmiştir.

## 3. Mekânsal Özilişki Analizi (Global Moran's I ve LISA)

KNN (k=8, row-standardized) ağırlık matrisi ile 362 ilan üzerinde hesaplanan Global Moran's I = 0.2072 (beklenen I = -0.0028, z = 9.4223, 999 permütasyon p = 0.001). Bu sonuç, benzer arazi birim fiyatlarının mekânda rastgele değil anlamlı biçimde kümelendiğini doğrulamaktadır.

Sağa çarpık fiyat dağılımının etkisini kontrol etmek amacıyla hesaplanan log1p(unit_tl_m2) üzerinde Global Moran's I = 0.4489 (z = 18.1013, p = 0.001) olarak çok daha güçlü pozitif mekânsal kümelenme göstermiştir. Ağırlık tanımına duyarlılık kontrolü için uygulanan mesafe bandı (eşik = 8,831.7 m) analizinde de I = 0.1047 (p = 0.002) ile pozitif mekânsal özilişki korunmuştur.

LISA yerel küme dağılımı: Anlamsız (p ≥ 0.05): 211, Düşük-Düşük (LL): 93, Yüksek-Yüksek (HH): 38, Düşük-Yüksek (LH): 19, Yüksek-Düşük (HL): 1. Mekânsal örüntü incelendiğinde Yüksek-Yüksek (HH) sıcak noktaların Karabük Merkez – Safranbolu kentsel yerleşim koridorunda yoğunlaştığı; Düşük-Düşük (LL) soğuk noktaların ise il genelindeki kırsal ve tarımsal çeperlerde toplandığı görülmektedir. Bu güçlü mekânsal bağımlılık, model doğrulamasında rastgele bölme yerine Mekânsal (Blok) Çapraz Doğrulama kullanılmasını zorunlu kılmıştır.

Şekil 2: Global Moran's I saçılım grafiği.

Şekil 3: LISA (Local Indicators of Spatial Association) küme haritası (p < 0.05).

## 4. Makine Öğrenmesi Modelleri, Mekânsal Blok CV ve SHAP

Random Forest, XGBoost ve LightGBM algoritmaları 5 dış mekânsal blok (K-Means koordinat kümelemesi ile GroupKFold) üzerinde karşılaştırılmıştır. Her algoritma hem varsayılan hem de iç mekânsal katlarda hiperparametre ayarlı (RandomizedSearchCV) olarak; ayrıca hem doğrudan TL/m² hem de log1p dönüştürülmüş hedefle (toplam 12 deney koşulu) değerlendirilmiştir. Tüm tahminler TL/m² ölçeğine dönüştürülerek ortak R², RMSE ve MAE metrikleri hesaplanmıştır.

En düşük dış blok RMSE’si Random Forest (Ayarlanmış, Doğrudan) modelinde 4,382.90 TL/m², R² = 0.1893 ve MAE = 1,916.63 TL/m² olarak elde edilmiştir. Dış mekânsal blok doğrulamasında R² değerinin muhafazakâr düzeyde kalması; (i) mekânsal blokların komşu parsellerden bilgi sızıntısını (spatial leakage) engellemesi, (ii) il genelinde kırsal tarla (58 TL/m²) ile merkezi ticari arsalar (63.224 TL/m²) arasındaki çok geniş fiyat aralığı ile uç değerlerin RMSE’yi büyütmesi ve (iii) ilanların %90’ından fazlasında emsal/gabari bilgisinin eksik olmasından kaynaklanmaktadır. Log1p hedefli LightGBM ve Random Forest modelleri ise daha düşük MAE (1.848–1.867 TL/m²) üreterek uç değerlere karşı hassasiyeti göstermiştir.

Şekil 4: Mekânsal (Blok) Çapraz Doğrulama coğrafi kümeleri (K=5).

En iyi model doğrudan TL/m² hedefiyle eğitildiğinden SHAP değerleri doğrudan TL/m² ölçeğinde yorumlanabilir. Ortalama mutlak SHAP etkisine göre en belirleyici 5 değişken: viirs_light (1611 TL/m²), builtup_ratio (523 TL/m²), m2 (291 TL/m²), elevation (242 TL/m²), dist_transit (172 TL/m²). Yüksek VIIRS gece ışığı ve 250 m çevrede yüksek yapılaşma payı (kentsel yoğunluk) birim değeri belirgin biçimde yükseltirken, büyük parsel alanı (m²) ve kentsel merkez/toplu taşıma/parklara uzaklığın artması birim fiyatı aşağı çekmektedir.

Şekil 5: En iyi modelin SHAP öznitelik etki dağılımı (Beeswarm).

Şekil 6: En iyi modelin SHAP ortalama mutlak önem sıralaması.

Şekil 7: En etkili 3 öznitelik için SHAP bağımlılık grafikleri.

Şekil 8: Örnek parsel için SHAP şelale (waterfall) açıklaması.

## 5. Arazi Değeri (TL/m²) ve Fiyat Endeksi Haritalama

Haritalama aşamasında, en düşük mekânsal CV RMSE’sini veren Random Forest modeli su yüzeyleri maskelenmiş düzenli kara ızgarasına uygulanmıştır. Tüm ızgara hücrelerinin karşılaştırılabilir olması için parsel nitelikleri sabit bir referans parsel profilinden alınmış, konuma bağlı 16 CBS/uzaktan algılama özniteliği her hücrede yerel katmanlardan hesaplanmıştır. Arazi Fiyat Endeksi, her hücre tahmininin çalışma alanı medyan tahminine oranının 100 ile çarpılmasıyla (Medyan = 100) üretilmiştir.

60 m çözünürlükte 1,120,352 kara hücresinin medyan tahmini 728 TL/m² (Endeks = 100) olarak hesaplanmıştır. Referans parsel profili: imar_durumu: Konut, m2: 2232.5, kaks_emsal: 0.3, gabari: 6.5, tapu_durumu: Müstakil Tapulu, kimden: Emlak Ofisinden. Değer ısı haritası ve fiyat endeksi haritası, Karabük Merkez, Safranbolu ve ilçe merkezlerinde yüksek değer odaklarını, kırsal alanlarda ise 100’ün altındaki endeks kuşaklarını açık biçimde ortaya koymaktadır.

Şekil 9: 60 m çözünürlüklü tahmini arazi değeri ısı haritası (TL/m²).

Şekil 10: Arazi Fiyat Endeksi haritası (Çalışma alanı medyanı = 100).

## 6. Karar Destek Sistemi Tasarımı (Web CBS Uygulaması)

Streamlit ve Folium tabanlı Web CBS uygulaması tamamen bağımsız (offline-first) yerel arka uç mimarisiyle geliştirilmiştir. Çalışma anında Google Earth Engine veya Google Maps API çağrısı yapılmaz; tüm GeoTIFF raster ve GeoPackage vektör katmanları ile Leaflet/jQuery istemci varlıkları sunucuda yerel olarak saklanır. Çevrimiçi OpenStreetMap altlık haritası yalnızca isteğe bağlı bir arka plan katmanıdır ve kapalı olduğunda uygulama yerel il sınırı ve ana yol katmanlarıyla tam işlevsel olarak çalışmaya devam eder. Uygulamanın her sayfasında proje başlığı, öğrenci adı, danışman bilgisi ve resmî ekspertiz olmadığına dair yasal uyarı görünür.

Bulut barındırma kararlılığı için 1,12 milyon hücrelik ızgara önbelleğe alınmakta (`@st.cache_resource`) ve sütun tipleri sıkıştırılarak (`float32`/`category`) RAM kullanımı ~442 MB’den ~119 MB’ye düşürülmüştür; senaryo simülasyonu düzgün aralıklı temsili hücrelerde (<1 sn), canlı yeniden eğitim ise yığınlı (chunked) tahmin ile düşük bellek ayak iziyle çalışır.

### 6.1. Uygulanan 9 Karar Destek İşlevi

| Konum | İşlev | Yerel Arka Uç Mekanizması | Hedef Kullanıcı |
|---|---|---|---|
| Sekme 1 | Harita tıklama & ilan seçme | Yerel raster/OSM örnekleme (`LocalGISEngine`) + ilan işaretçi seçimi | Alıcılar, Değerleme Uzmanları |
| Sekme 1 | İmar ve değer sınıfı filtreleme | 5 sınıflı kantil değer katmanı + istenen/tahmin renklendirmesi | Tüm Kullanıcılar |
| Sekme 2 | ±%15 makul fiyat kontrolü | Mevcut ilan veya yeni el girişi için Ucuz / Makul / Pahalı etiketi | Arazi Alıcıları |
| Sekme 2 | Bütçe, alan ve imar fırsat araması | Fiyat avantajına göre sıralama + en iyi 5 seçeneğin haritada vurgulanması | Arazi Alıcıları |
| Sekme 3 | Arazi Fiyat Endeksi haritası | 60 m ızgara üzerinde Çalışma Alanı Medyanı = 100 tematik raster + gösterge | Belediyeler, Vergilendirme |
| Sekme 3 | Senaryo simülasyonu (What-If) | Emsal/imar değişikliği ile yeni metro/durak veya park uzaklık güncellemesi | Planlama, Kamulaştırma |
| Sekme 4 | Yeni veri yükleme (CSV/GeoJSON) | Sütun, tip, kategori, sınır/su doğrulaması + yerel öznitelik tamamlama | Değerleme Uzmanları, Kurumlar |
| Sekme 4 | Canlı model yeniden eğitme | Ortak mekânsal bloklarda önce/sonra R²-RMSE, sürüm/tarih, harita yenileme | Değerleme Uzmanları, Kurumlar |
| Sekme 5 | Sonuç indirme ve SHAP şeffaflığı | Anonim CSV/GeoJSON dışa aktarımı + model karşılaştırma ve SHAP grafikleri | Tüm Kullanıcılar |

### 6.2. Gerçek Veriden Örnek Karar Destek Çıktıları

Aktif modelin 362 Karabük ilanı üzerindeki ±%15 makul fiyat değerlendirmesinde 199 ilan 'Ucuz', 93 ilan 'Makul' ve 70 ilan 'Pahalı' olarak sınıflandırılmıştır. Her sınıftan temsili anonim parsel örnekleri aşağıdadır:

Örnek Senaryo Sonuçları: (1) Emsal/İmar değişikliği senaryosunda (Konut → Ticari, KAKS = 1.20; 15,140 temsili kara hücresi) ortalama tahmini değer 950 TL/m²’den 1,706 TL/m²’ye (+101.0%, maks. artış +962 TL/m²) yükselmiştir. (2) Çalışma alanı merkezinde yeni bir toplu taşıma durağı eklenmesi senaryosunda yakın çevredeki 289 hücre etkilenmiş ve en yüksek yerel artış +530 TL/m² olarak hesaplanmıştır.

### 6.3. Kısıtlar ve Yasal Uyarı

Bulgular satış işlemi gerçekleşmiş tapu bedellerine değil, kamuya açık ilan teklif fiyatlarına dayanır. Pazarlık payı, eksik emsal/gabari kayıtları ve parsel konumunun ilan haritasındaki hassasiyeti tahmin belirsizliğini etkiler. Emsal ve yeni altyapı senaryoları eğitilmiş modelin kesitsel duyarlılığını yansıtır; doğrudan nedensel etki ölçümü olarak yorumlanmamalıdır.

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

Özel Rapor Eki (ozel_rapor_eki_referans.xlsx), anonim parsel kimliğiyle (PARSEL_0001..0362) gerçek ilan numarası, ilan tarihi, URL ve toplama tarihini eşleştirir. Gizlilik kuralı gereği GitHub ve Zenodo dışında tutulmuş olup yalnızca ders danışmanına özel olarak teslim edilir.


---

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
