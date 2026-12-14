"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 7
Otomatik Kapsamlı Proje Raporu Üretici (Word .docx ve Markdown .md).

Tüm bulguları (project_config.yaml, moran_summary.json, model_comparison.csv,
data_dictionary.md ve 300 DPI haritalar/SHAP grafikleri) tek bir kurumsal
akademik raporda birleştirir.

Kullanım:
    python report/build_docx_report.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any

import pandas as pd
import yaml
from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


FEATURE_RATIONALES = (
    ("imar_durumu", "İzin verilen kullanım türü, parselin geliştirme seçeneklerini belirler (Gluszak ve Zygmunt, 2018)."),
    ("m2", "Parsel büyüklüğü kullanım seçenekleri, toplam yatırım ve alıcı kitlesi üzerinden birim fiyatla ilişkilendirilebilir (Ritter vd., 2020)."),
    ("kaks_emsal", "Arsaya oranla yapılabilecek kat alanını gösterir ve geliştirme kapasitesini temsil eder (Gluszak ve Zygmunt, 2018)."),
    ("gabari", "Yapı yüksekliği sınırını temsil eder. Aynı emsal değerinde bile uygulanabilir kat düzeni değişebilir."),
    ("tapu_durumu", "İlanda beyan edilen mülkiyet biçimi, devrin nasıl yapılabileceği ve parselin kullanım esnekliği için bir göstergedir."),
    ("kimden", "İlanın sahibinden veya aracıdan geldiğini gösterir. Teklif fiyatlarındaki pazarlama kanalı farkını denetlemek için kullanıldı."),
    ("ndvi_mean", "150 m çevrede bitki örtüsü yoğunluğunu ölçer. Yeşillik, çevresel niteliği temsil eder (Gibbons vd., 2014)."),
    ("ndbi_mean", "150 m çevrede yapılaşmış yüzeylere duyarlı spektral göstergedir. Mevcut yerleşim dokusunu temsil eder."),
    ("mndwi_mean", "150 m çevrede açık su yüzeylerine duyarlı spektral göstergedir. Su çevresinin yerel payı hakkında bilgi sağlar (Gibbons vd., 2014)."),
    ("viirs_light", "Gece aydınlatması, yerleşim ve ekonomik faaliyet yoğunluğu için dolaylı bir göstergedir (Henderson vd., 2012)."),
    ("elevation", "Rakım, topoğrafik konumu ve erişim ya da altyapı koşullarında görülebilecek farklılıkları temsil eder."),
    ("slope_deg", "Eğim, yapılaşma ve arazi hazırlığı için konumdan konuma değişen zorlukları temsil eder (Huang ve Hewings, 2021)."),
    ("land_cover", "150 m çevrede baskın örtü türü, yerleşim, tarım ve bitki örtüsü gibi farklı çevreleri ayırt eder."),
    ("builtup_ratio", "250 m çevrede yapılaşmış alanın payı, parselin yerleşim içindeki konumunu ve mevcut kentsel dokuyu temsil eder."),
    ("builtup_chg", "2020 ve yakın dönem arasındaki yapılaşma olasılığı farkı, yakın çevredeki gelişim değişimini temsil eder."),
    ("dist_center", "En yakın belirlenmiş merkeze uzaklık, iş ve hizmet yoğunlaşmasına erişimin yaklaşık göstergesidir (Ritter vd., 2020)."),
    ("dist_road", "Ana yola uzaklık karayolu erişimini temsil eder. Çok yakın konumlarda trafik ve gürültü de etkili olabilir."),
    ("dist_transit", "Toplu taşıma durağına veya istasyonuna uzaklık, araçsız erişim imkânını temsil eder (Higgins ve Kanaroglou, 2016)."),
    ("dist_school", "En yakın okula uzaklık, eğitim hizmetine erişimi ve konut kullanımına uygunlukla ilgili çevre koşullarını temsil eder."),
    ("dist_hosp", "En yakın sağlık tesisine uzaklık, temel sağlık hizmetine erişimin yaklaşık göstergesidir."),
    ("dist_park", "Parka uzaklık, rekreasyon amaçlı yeşil alana erişimi temsil eder (Gibbons vd., 2014)."),
    ("dist_water", "Su kütlesine uzaklık, su kenarındaki çevresel olanaklara yakınlığı temsil eder. Ölçüm taşkın riskini doğrudan hesaplamaz (Gibbons vd., 2014)."),
)


def load_config(root: Path) -> Dict[str, Any]:
    with open(root / "config" / "project_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def add_heading_styled(doc: Document, text: str, level: int = 1) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1B, 0x5E, 0x20)


def add_image_if_exists(doc: Document, img_path: Path, caption: str, width_in: float = 6.0) -> None:
    if img_path.exists():
        doc.add_picture(str(img_path), width=Inches(width_in))
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
        p = doc.add_paragraph(caption)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].italic = True
        p.runs[0].font.size = Pt(9.5)
    else:
        doc.add_paragraph(f"[Görsel henüz üretilmedi: {img_path.name} — ilgili analiz betiği çalıştırılınca otomatik eklenecektir.]")


def build_report(root: Path) -> None:
    cfg = load_config(root)
    proj = cfg["project"]
    sa = cfg["study_area"]
    links = cfg["links"]
    zenodo_doi = links["zenodo_doi"] or "Arşivlemeden sonra eklenecek"
    live_app_url = links["live_app_url"] or "Yayımdan sonra eklenecek"
    members = cfg.get("team_members", [])

    doc = Document()
    doc.core_properties.title = proj["title"]
    doc.core_properties.author = ", ".join(member["name"] for member in members)
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr"):
        border.getparent().remove(border)
    required_results = (
        "data/processed/regression_dataset.csv", "outputs/figures/moran_summary.json",
        "outputs/figures/shap_beeswarm.png", "data/processed/price_index_30m.tif",
    )
    has_results = all((root / item).is_file() for item in required_results)
    if not has_results:
        doc.add_paragraph("Çalışma taslağı. Gerçek veri ve analiz sonuçları tamamlanınca güncellenecek.")

    # =========================================================================
    # KAPAK SAYFASI (Yönerge Sayfa 4-5 Zorunlu Bilgileri)
    # =========================================================================
    p_uni = doc.add_paragraph()
    p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_uni = p_uni.add_run(
        f"{proj['university'].replace('i', 'İ').upper()}\n{proj['department'].replace('i', 'İ').upper()}\n"
    )
    r_uni.bold = True
    r_uni.font.size = Pt(14)

    p_course = doc.add_paragraph()
    p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_c = p_course.add_run(f"{proj['course_code_primary']} / {proj['course_code_secondary']} {proj['course_name']} — Final Projesi Raporu\n")
    r_c.font.size = Pt(12)

    p_title = doc.add_paragraph(style="Title")
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_t = p_title.add_run(f"\n{proj['title']}\n")
    r_t.bold = True
    r_t.font.size = Pt(18)
    r_t.font.color.rgb = RGBColor(0, 0, 0)

    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    member_lines = "\n".join(f"{m['name']} — Öğrenci No: {m['student_id']}" for m in members)
    p_meta.add_run(
        f"\nProje Ekibi:\n{member_lines}\n\n"
        f"{proj['advisor']}\n\n"
        f"Çalışma Alanı: {sa['district']} / {sa['province']} ({sa['country']})\n"
        f"Teslim Tarihi: {proj['deadline']}\n\n"
        f"GitHub Deposu: {links['github_repo']}\n"
        f"Zenodo DOI: {zenodo_doi}\n"
        f"Canlı Web CBS Uygulaması: {live_app_url}\n"
    )
    doc.add_page_break()

    # =========================================================================
    # 1. GİRİŞ, AMAÇ VE ÇALIŞMA ALANI
    # =========================================================================
    add_heading_styled(doc, "1. Giriş, Proje Amacı ve Çalışma Alanı", level=1)
    doc.add_paragraph(
        f"Bu proje, {sa['province']} / {sa['district']} çalışma alanında Tarla/Arsa birim değerini (TL/m² ve "
        "Arazi Fiyat Endeksi) tahmin etmek amacıyla Coğrafi Bilgi Sistemleri (CBS), uzaktan algılama "
        "(Google Earth Engine), OpenStreetMap erişilebilirlik analizi ve makine öğrenmesi yöntemlerini "
        "bütünleştiren açık kaynaklı bir Karar Destek Sistemi geliştirmeyi amaçlamaktadır."
    )
    doc.add_paragraph(
        "Sistem şu dört karar destek kullanımı için tasarlanmıştır. "
        "(1) Arazi alıcıları için ±%15 makul fiyat kontrolü (ucuz/makul/pahalı) ve bütçe-imar bazlı fırsat tespiti; "
        "(2) Değerleme uzmanları için SHAP açıklamalı karşılaştırmalı emsal desteği; "
        f"(3) Belediyeler ve vergilendirme birimleri için çalışma alanı medyanı = 100 olacak şekilde {sa['grid_resolution_m']} m ızgarada "
        "Arazi Fiyat Endeksi haritaları; "
        "(4) Kamulaştırma ve kentsel planlama için emsal değişikliği veya yeni metro/park yatırımlarının "
        "değer etkisini ölçen etkileşimli senaryo analizi."
    )
    doc.add_paragraph(
        f"Sentinel-2 RGB Görüntü Tarihi: {sa['sentinel2_image_date']} | "
        f"İlan Toplama Tarihleri: {sa['listing_collection_start'] or 'Bekleniyor'} – {sa['listing_collection_end'] or 'Bekleniyor'} | "
        f"Projeksiyon Sistemi: {sa['crs_projected']} (UTM) ve {sa['crs_geographic']} (WGS84)."
    )
    add_image_if_exists(
        doc,
        root / "outputs" / "maps" / "01_calisma_alani_sentinel2_rgb.png",
        "Şekil 1: Çalışma alanının güncel Sentinel-2 RGB görüntüsü ve toplanan satılık arsa ilan konumları.",
    )

    # =========================================================================
    # 2. VERİ KAYNAKLARI, ÖN İŞLEME VE ÖZNİTELİK MÜHENDİSLİĞİ
    # =========================================================================
    add_heading_styled(doc, "2. Veri Kaynakları, Ön İşleme ve Öznitelik Mühendisliği", level=1)
    doc.add_paragraph(
        "Çalışma protokolü, ilanların kamuya açık sitelerden elle toplanmasını ve parsel merkezlerinin "
        "doğrulanmasını öngörür. Satıcı adı ve telefon kaydedilmez. İlanın teklif fiyatı alana bölünerek "
        "TL/m² hedefi hesaplanır. Gerçek ilan numarası ve bağlantı özel ekte tutulur."
    )
    doc.add_paragraph(
        "Hedonik fiyatlama yaklaşımı (Rosen, 1974), imar, erişilebilirlik ve çevresel konum "
        "özelliklerinin teklif fiyatıyla ilişkisini incelemek için temel sağlar. GEE katmanları ve "
        "OSM geometrileri yerel olarak örneklenir. Veri sözlüğü kaynakları, tarihleri, birimleri ve "
        "doğal çözünürlük ile çıktı çözünürlüğü ayrımını gösterir."
    )
    if has_results:
        data = pd.read_csv(root / "data/processed/regression_dataset.csv")
        summary_path = root / "data/processed/listing_cleaning_summary.json"
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            if summary["retained_rows"] != len(data):
                raise ValueError("İlan temizlik özeti ile regresyon veri setinin satır sayısı uyuşmuyor.")
            doc.add_paragraph(
                f"Temizliğe {summary['input_rows']} aday ilan girdi. Geçerlilik kontrollerinde "
                f"{summary['invalid_rows']} kayıt elendi. Tekrarlanan ilan veya çakışan parsel kontrolleri "
                f"{summary['duplicate_or_conflicting_rows']} kaydı, çalışma alanı sınırı ve su maskesi "
                f"kontrolü ise {summary['out_of_area_or_water_rows']} kaydı çıkardı. "
                f"Analiz veri setinde {summary['retained_rows']} kayıt kaldı."
            )
        doc.add_paragraph(
            f"Analiz {len(data)} geçerli ilanı içerir. İlan yayın aralığı "
            f"{data['ilan_tarihi'].min()} ile {data['ilan_tarihi'].max()} arasındadır. "
            f"Örnek medyan ilan birim fiyatı {data['unit_tl_m2'].median():,.0f} TL/m²’dir."
        )
        missing = data[["kaks_emsal", "gabari"]].isna().sum()
        doc.add_paragraph(
            f"Emsal {missing['kaks_emsal']} ilanda (%{100 * missing['kaks_emsal'] / len(data):.1f}), "
            f"gabari {missing['gabari']} ilanda (%{100 * missing['gabari'] / len(data):.1f}) eksikti. "
            "Yayımlanan tabloda bu değerler boş bırakıldı. Modelde sayısal boşluklar ilgili eğitim "
            "bölümünün medyanı ile dolduruldu. Bu iki değişkendeki düşük gözlem oranı, özellikle "
            "emsal senaryolarının yorumunu sınırlar."
        )
    rationale_heading = "Özniteliklerin seçilme gerekçeleri"
    add_heading_styled(doc, rationale_heading, level=2)
    rationale_intro = (
        "Aşağıdaki gerekçeler modelin aday girdilerini açıklar. Literatürdeki ilişkilerden Karabük "
        "için bir etki yönü varsayılmadı. Erişilebilirlik ölçüleri metre cinsinden kuş uçuşu uzaklıktır. "
        "Her girdinin kaynağı, gözlem tarihi ve çözünürlüğü GitHub deposundaki "
        "data/processed/data_dictionary.md dosyasında yer alır."
    )
    doc.add_paragraph(rationale_intro)
    rationale_table = doc.add_table(rows=1, cols=2)
    rationale_table.style = "Light Shading Accent 1"
    rationale_table.rows[0].cells[0].text = "Öznitelik"
    rationale_table.rows[0].cells[1].text = "Seçilme gerekçesi"
    rationale_table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    rationale_table.columns[0].width = Inches(1.45)
    rationale_table.columns[1].width = Inches(4.55)
    for feature, reason in FEATURE_RATIONALES:
        cells = rationale_table.add_row().cells
        cells[0].text = feature
        cells[1].text = reason
    for row in rationale_table.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        row.cells[0].width = Inches(1.45)
        row.cells[1].width = Inches(4.55)

    # =========================================================================
    # 3. MEKÂNSAL ÖZİLİŞKİ (GLOBAL MORAN'S I VE LISA)
    # =========================================================================
    add_heading_styled(doc, "3. Mekânsal Özilişki Analizi (Global Moran's I ve LISA)", level=1)
    moran_path = root / "outputs" / "figures" / "moran_summary.json"
    if moran_path.exists():
        ms = json.loads(moran_path.read_text(encoding="utf-8"))
        u = ms["unit_tl_m2"]
        if u["p_sim"] >= .05:
            interpretation = "Yüzde 5 düzeyinde mekânsal özilişki için yeterli kanıt bulunmadı."
        elif u["morans_I"] > u["expected_I"]:
            interpretation = "Sonuç, benzer birim fiyatların mekânsal kümelenmesiyle uyumludur."
        else:
            interpretation = "Sonuç, komşu birim fiyatların mekânsal ayrışmasıyla uyumludur."
        doc.add_paragraph(
            f"{ms['weights']} ile {ms['n_points']} ilan için Global Moran I = {u['morans_I']}, "
            f"z = {u['z_sim']}, permütasyon p = {u['p_sim']}. {interpretation}"
        )
        counts = ms.get("lisa_cluster_counts", {})
        if counts:
            doc.add_paragraph("LISA küme sayıları. " + ", ".join(f"{key} {value}" for key, value in counts.items()) + ".")
    add_image_if_exists(doc, root / "outputs" / "figures" / "moran_scatterplot.png", "Şekil 2: Global Moran's I saçılım grafiği.", 4.25)
    add_image_if_exists(doc, root / "outputs" / "maps" / "02_lisa_kume_haritasi.png", "Şekil 3: LISA (Local Indicators of Spatial Association) küme haritası (p < 0.05).", 4.5)

    # =========================================================================
    # 4. MODEL GELİŞTİRME, MEKÂNSAL BLOK CV VE SHAP
    # =========================================================================
    add_heading_styled(doc, "4. Makine Öğrenmesi Modelleri, Mekânsal Blok CV ve SHAP", level=1)
    doc.add_paragraph(
        f"Değerlendirme, Random Forest, XGBoost ve LightGBM için {cfg['modeling']['spatial_cv_folds']} dış mekânsal "
        "blok kullanır. Varsayılan ve ayarlanmış modeller doğrudan ve log1p hedefleriyle karşılaştırılır. "
        "Hiperparametreler iç mekânsal katlarda seçilir. R², RMSE ve MAE, dış blok tahminlerinin TL/m² "
        "ölçeğine dönüştürülmesiyle hesaplanır."
    )

    comp_path = root / "models" / "model_comparison.csv"
    if comp_path.exists():
        cdf = pd.read_csv(comp_path)
        best = cdf.iloc[0]
        doc.add_paragraph(
            f"En düşük dış blok RMSE’si {best['Model']} ({best['Ayarlama']}, {best.get('Hedef', 'log1p')}) "
            f"için {best['RMSE_TL_m2']:,.2f} TL/m², R² ise {best['R2_SpatialCV']:.4f} oldu."
        )
        table = doc.add_table(rows=1, cols=len(cdf.columns))
        table.style = "Light Grid Accent 1"
        for i, col in enumerate(cdf.columns):
            table.rows[0].cells[i].text = str(col)
        for _, row in cdf.iterrows():
            cells = table.add_row().cells
            for i, col in enumerate(cdf.columns):
                cells[i].text = str(row[col])

    add_image_if_exists(doc, root / "outputs" / "maps" / "03_mekansal_cv_bloklari.png", "Şekil 4: Mekânsal (Blok) Çapraz Doğrulama coğrafi kümeleri.", 5.2)
    importance = root / "outputs/figures/shap_importance.csv"
    if importance.is_file():
        top = pd.read_csv(importance).head(3)
        doc.add_paragraph("Ortalama mutlak SHAP’a göre öne çıkan model girdileri "
                          + ", ".join(top["feature"].astype(str)) + ".")
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_beeswarm.png", "Şekil 5: En iyi modelin SHAP öznitelik etki dağılımı (Beeswarm).", 5.8)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_importance_bar.png", "Şekil 6: En iyi modelin SHAP ortalama mutlak önem sıralaması.", 5.8)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_dependence_top3.png", "Şekil 7: En etkili 3 öznitelik için SHAP bağımlılık grafikleri.", 6.0)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_waterfall_sample.png", "Şekil 8: Örnek parsel için SHAP şelale (waterfall) açıklaması.", 5.6)

    # =========================================================================
    # 5. ARAZİ DEĞERİ HARİTALAMA VE FİYAT ENDEKSİ (MEDYAN = 100)
    # =========================================================================
    add_heading_styled(doc, "5. Arazi Değeri (TL/m²) ve Fiyat Endeksi Haritalama", level=1)
    doc.add_paragraph(
        "Haritalama, en düşük mekânsal CV RMSE’sini veren modeli su yüzeyleri maskelenmiş düzenli "
        "ızgaraya uygular. Parsel nitelikleri sabit bir referans profilinden alınır. Endeks, her hücre "
        "tahmininin çalışma alanı medyan tahminine oranının 100 ile çarpılmasıyla hesaplanır."
    )
    grid_summary = root / "data/processed/grid_summary.json"
    if grid_summary.is_file():
        grid = json.loads(grid_summary.read_text(encoding="utf-8"))
        profile = ", ".join(f"{key} {value}" for key, value in grid["profile"].items())
        doc.add_paragraph(
            f"{grid['resolution_m']} m çözünürlükte {grid['land_cells']:,} kara hücresinin medyan tahmini "
            f"{grid['median_tl_m2']:,.0f} TL/m²’dir. Referans profil {profile}."
        )
    add_image_if_exists(doc, root / "outputs" / "maps" / "04_arazi_degeri_isi_haritasi.png", f"Şekil 9: {sa['grid_resolution_m']} m çözünürlüklü tahmini arazi değeri ısı haritası (TL/m²).")
    add_image_if_exists(doc, root / "outputs" / "maps" / "05_arazi_fiyat_endeksi_haritasi.png", "Şekil 10: Arazi Fiyat Endeksi haritası (Çalışma alanı medyanı = 100).")

    # =========================================================================
    # 6. KARAR DESTEK SİSTEMİ TASARIMI VE BAĞIMSIZ WEB CBS MİMARİSİ
    # =========================================================================
    add_heading_styled(doc, "6. Karar Destek Sistemi Tasarımı (Web CBS Uygulaması)", level=1)
    doc.add_paragraph(
        "Streamlit ve Folium tabanlı Web CBS uygulaması tamamen bağımsız (offline-first) yerel arka uç "
        "mimarisiyle geliştirilmiştir. Çalışma anında Google Earth Engine veya Google Maps API çağrısı "
        "yapılmaz; tüm GeoTIFF raster ve GeoPackage vektör katmanları sunucuda yerel olarak saklanır. "
        "Çevrimiçi altlık harita yalnızca isteğe bağlı bir katman olarak eklenmiştir ve kapatıldığında "
        "uygulama yerel sınır ve yol katmanlarıyla çalışmaya devam eder."
    )
    doc.add_paragraph(
        "Uygulama; harita tıklama ile anlık yerel değer tahmini, ±%15 makul fiyat kontrolü, bütçe/alan/imar "
        "araması, imar ve değer sınıfı filtreleme, emsal ve yeni metro/park senaryo simülasyonu, Medyan=100 "
        "Fiyat Endeksi haritası, sütun ve ilçe sınırı doğrulamalı CSV/GeoJSON yükleme, canlı model yeniden "
        "eğitme (sürüm/tarih ve öncesi-sonrası doğruluk karşılaştırmalı) ve CSV/GeoJSON sonuç indirme "
        "işlevlerinin tamamını sunmaktadır."
    )
    doc.add_paragraph(
        "Bulgular ilan tekliflerine dayanır. Gerçek satışlar, eksik ilan ayrıntıları ve hangi ilanların kesin "
        "parsel konumu sunduğu sonuçların yorumunu sınırlar. Emsal ve altyapı senaryoları model duyarlılığını "
        "gösterir ve nedensel etki ölçümü olarak yorumlanamaz."
    )
    doc.add_paragraph(proj["disclaimer"])

    # =========================================================================
    # 7. KAYNAKÇA VE ÖZEL EK NOTU
    # =========================================================================
    add_heading_styled(doc, "7. Kaynakça ve Özel Rapor Eki", level=1)
    doc.add_paragraph(
        "• Rosen, S. (1974). Hedonic prices and implicit markets: Product differentiation in pure competition. "
        "Journal of Political Economy, 82(1), 34–55.\n"
        "• Gluszak, M. ve Zygmunt, R. (2018). Development density, administrative decisions, and land values. "
        "Land Use Policy, 70, 153–161. https://doi.org/10.1016/j.landusepol.2017.10.036\n"
        "• Ritter, M., Hüttel, S., Odening, M. ve Seifert, S. (2020). Revisiting the relationship between land price "
        "and parcel size in agriculture. Land Use Policy, 97, 104771. https://doi.org/10.1016/j.landusepol.2020.104771\n"
        "• Gibbons, S., Mourato, S. ve Resende, G. M. (2014). The amenity value of English nature. "
        "Environmental and Resource Economics, 57, 175–196. https://doi.org/10.1007/s10640-013-9664-9\n"
        "• Henderson, J. V., Storeygard, A. ve Weil, D. N. (2012). Measuring economic growth from outer space. "
        "American Economic Review, 102(2), 994–1028. https://doi.org/10.1257/aer.102.2.994\n"
        "• Huang, Y. ve Hewings, G. (2021). More reliable land price index: Is there a slope effect? "
        "Land, 10(3), 261. https://doi.org/10.3390/land10030261\n"
        "• Higgins, C. D. ve Kanaroglou, P. S. (2016). Forty years of modelling rapid transit’s land value uplift "
        "in North America. Transport Reviews, 36(5), 610–634. https://doi.org/10.1080/01441647.2016.1174748\n"
        "• Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5–32.\n"
        "• Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. ACM SIGKDD.\n"
        "• Ke, G., et al. (2017). LightGBM: A highly efficient gradient boosting decision tree. NeurIPS.\n"
        "• Lundberg, S. M., & Lee, S. I. (2017). A unified approach to interpreting model predictions (SHAP). NeurIPS.\n"
        "• Anselin, L. (1995). Local Indicators of Spatial Association—LISA. Geographical Analysis, 27(2), 93–115.\n"
        "• Gorelick, N., et al. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. Remote Sensing of Environment."
    )
    doc.add_paragraph(
        "Özel ek, anonim parsel kimliğiyle gerçek ilan numarası ve bağlantıyı eşleştirir. "
        "Bu dosya danışmana özel olarak teslim edilir."
    )

    out_docx = root / "report" / "Kapsamli_Proje_Raporu.docx"
    out_md = root / "report" / "Kapsamli_Proje_Raporu.md"
    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_docx)

    # Eşzamanlı Markdown raporu da oluştur (YOL_HARITASI uyumu)
    md_parts = [
        f"# {proj['title']}",
        "",
        f"- **Ders:** {proj['course_code_primary']} / {proj['course_code_secondary']} {proj['course_name']} — {proj['department']}, {proj['university']}",
        f"- **{proj['advisor']}**",
        f"- **Proje Ekibi:** " + ", ".join(f"{m['name']} (`{m['student_id']}`)" for m in members),
        f"- **Çalışma Alanı:** {sa['district']} / {sa['province']}",
        f"- **GitHub:** {links['github_repo']} | **Zenodo DOI:** {zenodo_doi} | **Canlı Sistem:** {live_app_url}",
        "",
        "---",
        "",
    ]
    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        if para.style and para.style.name.startswith("Heading"):
            level = "###" if para.style.name == "Heading 2" else "##"
            md_parts.append(f"{level} {txt}\n")
        else:
            md_parts.append(f"{txt}\n")
        if txt == rationale_intro:
            md_parts.extend([
                "| Öznitelik | Seçilme gerekçesi |",
                "|---|---|",
                *(f"| `{feature}` | {reason} |" for feature, reason in FEATURE_RATIONALES),
                "",
            ])

    dict_path = root / "data" / "processed" / "data_dictionary.md"
    if dict_path.exists():
        md_parts.append("\n---\n")
        md_parts.append(dict_path.read_text(encoding="utf-8"))

    comp_md_path = root / "models" / "model_comparison.md"
    if comp_md_path.exists():
        md_parts.append("\n## Model Karşılaştırma Tablosu\n")
        md_parts.append(comp_md_path.read_text(encoding="utf-8"))

    out_md.write_text("\n".join(md_parts), encoding="utf-8")
    print(f"[OK] Kapsamlı Word ve Markdown Raporu oluşturuldu:\n     - {out_docx}\n     - {out_md}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    build_report(project_root)
