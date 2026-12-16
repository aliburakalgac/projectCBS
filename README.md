# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

**Ders:** CME434 / BSM419 Coğrafi Bilgi Sistemleri, Bilgisayar Mühendisliği Bölümü, Karabük Üniversitesi

<!-- TESLIM_BILGILERI_BASLA -->

**Danışman:** Dr. Öğr. Üyesi Sohaib K. M. Abujayyab

| Ad soyad | Öğrenci numarası |
|---|---|
| Ali Burak ALGAÇ | 2110206022 |
| Mustafa BAKIR | 2210205058 |

- [GitHub deposu](https://github.com/aliburakalgac/projectCBS)
- [Canlı uygulama](https://aliburakalgac-projectcbs-appapp-p5s9no.streamlit.app/)
- [![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25208405.svg)](https://doi.org/10.5281/zenodo.25208405)

<!-- TESLIM_BILGILERI_BITIR -->

## Proje Özeti

Bu proje, Karabük ilinde **tarla ve arsa** ilanlarının birim fiyatını (`TL/m²`) tahmin eden ve bu tahminlerden **Arazi Fiyat Endeksi** (medyan = 100) üreten bir CBS karar destek sistemi sunar. Sistem:

- **Arazi Alıcıları** için ±%15 makul fiyat kontrolü (*Ucuz / Makul / Pahalı*) ve bütçe/imar bazlı fırsat araması,
- **Değerleme Uzmanları** için SHAP açıklamalı mekânsal regresyon çıktıları,
- **Belediyeler ve Vergilendirme** için 60 m düzenli ızgara tabanlı Arazi Fiyat Endeksi haritaları,
- **Kamulaştırma ve Planlama** için etkileşimli senaryo simülasyonu (*emsal değişikliği, yeni metro/toplu taşıma durağı veya park ekleme*) sağlar.

> **Bilgilendirme:** Bu sistemden üretilen tüm değerleme tahminleri yalnızca yol gösterici amaçlıdır; lisanslı bir gayrimenkul değerleme uzmanının resmî ekspertizi değildir.

---

## Veri ve gizlilik

İlan verisi ders yönergesi uyarınca elle toplanır. Ham Excel ve özel ilan referansı eki `data/raw/` altında kalır. GitHub ve Zenodo paketi yalnızca anonim veri, türetilmiş öznitelikler ve çalıştırmak için gerekli yerel katmanları içerir. Uygulama üzerinden yeniden eğitim, yükleyenin oturumunda çalışır.

## Kurulum ve tekrar üretim

Python 3.13 ile doğrulanan yerel kurulum:

```bash
python -m pip install -r requirements.txt
```

Anonim veri, model ve yerel harita katmanlarıyla hazırlanmış sürümü çalıştırmak için:

```bash
python -m streamlit run app/app.py
```

Yayımlanan anonim regresyon verisi ve hazır CBS katmanlarıyla analizleri yeniden üretmek için:

```bash
python -X utf8 scripts/04_moran_and_lisa_analysis.py
python -X utf8 scripts/05_train_tune_spatial_cv_shap.py
python -X utf8 scripts/06_generate_30m_value_maps.py
python -X utf8 scripts/prepare_final.py metadata
python -X utf8 scripts/prepare_final.py audit
```

Çalışma alanı ve ekip bilgileri `config/project_config.yaml` dosyasındadır. Ham verilere yetkili ekip, doğru çalışma kitabını açıkça belirterek veri hattını baştan çalıştırabilir:

```bash
python scripts/prepare_final.py osm
python scripts/prepare_final.py gee
# Üretilen gee/gee_hazir.js dosyasını Earth Engine Code Editor'da çalıştırın.
# GeoTIFF dosyalarını data/rasters/ altına, gerçek çalışma kitabını data/raw/ altına koyun.
python -X utf8 scripts/prepare_final.py ilan-kontrol --input "data/raw/ilan_toplama_sablonu_guncel.xlsx"
python -X utf8 scripts/prepare_final.py run --input "data/raw/ilan_toplama_sablonu_guncel.xlsx"
python -X utf8 scripts/prepare_final.py audit
```

- Earth Engine kodu OSM çalışma alanını kullanır. Dışa aktarılan görüntüler modelin girdisidir. OSM verisi © OpenStreetMap katkıcılarıdır.
- `ilan_toplama_sablonu.xlsx` boş veri giriş şablonudur. Yayımlanan analize kaynak olan özel dosya `ilan_toplama_sablonu_guncel.xlsx` dosyasıdır. Yeni bir veriyle çalışırken `--input` yolunu ve yapılandırmadaki tarih aralıklarını güncelleyin.
- İlk kayıtları 300 ilan veya uydu dosyaları hazır olmadan kontrol etmek için `python scripts/prepare_final.py ilan-kontrol` çalıştırın. Komut dosya yazmadan sorunlu satırları bildirir. Yerel sınır ve su katmanları mevcutsa konumu da kontrol eder.
- Başlangıç veri paketi `data/processed/`, `data/rasters/`, `data/vectors/` ve güvenilir `models/` dosyalarını birlikte içermelidir. Kurulum dışındaki Web CBS çalışması yerel dosyalara dayanır. Çevrimiçi OSM altlığı isteğe bağlıdır. Leaflet ve jQuery uygulamayla birlikte gelir.
- Eğitim, dış mekânsal bloklarda model karşılaştırır ve iç bloklarda hiperparametre seçer. Haritadaki tahminler ilan fiyatı düzeyindedir. Izgarada sabit referans parsel profili kullanılır.
- Analiz betikleri sırasıyla hazırlığı, OSM/GEE örneklemesini, Global Moran I ve LISA’yı, model karşılaştırması ve SHAP’ı, 60 m tahmin ve endeks haritalarını ve nihai raporu üretir. `grid_features_30m.parquet`, `grid_predictions_30m.tif` ve `price_index_30m.tif` dosyalarının çözünürlüğü 60 m’dir. Defterler ara sonuçları incelemek için `notebooks/` altındadır.
- Öğrenci adları, bağlantılar ve DOI ayarlara girildikten sonra `metadata` README, Zenodo ve raporu eşitler. `audit` son paket denetimidir ve teslim bileşenleri eksikse hata verir.

## Web CBS yayını

[Streamlit Community Cloud](https://share.streamlit.io/) üzerinden `aliburakalgac/projectCBS` deposunu, `main` dalını ve `app/app.py` giriş dosyasını seçin. **Advanced settings** bölümünde Python 3.13 seçin ve **Deploy** düğmesine basın. Uygulama, depoda bulunan anonim model ve veri dosyalarını kullanır. Yayın açıldığında bağlantısını `config/project_config.yaml` dosyasına ekleyin.

## Yerel testler

```bash
python -X utf8 tests/test_offline_and_features.py
python -X utf8 tests/test_pipeline_integration.py
```

Entegrasyon testi sentetik parselleri ve harita girdilerini geçici klasörde üretir. Earth Engine ve OSM dışa aktarımları gerçek alan için ayrı doğrulanır.

## Lisans

Projenin özgün kaynak kodu [MIT Lisansı](LICENSE) kapsamındadır. Üçüncü taraf veri katmanları ve uygulamayla gelen kütüphaneler kendi lisanslarıyla kullanılır. Veri kaynakları ve katmanların kökeni [veri sözlüğünde](data/processed/data_dictionary.md) belirtilmiştir.
