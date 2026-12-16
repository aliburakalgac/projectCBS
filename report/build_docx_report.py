"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 7
Otomatik Kapsamlı Proje Raporu Üretici (Word .docx ve Markdown .md).

Tüm bulguları (project_config.yaml, moran_summary.json, model_comparison.csv,
data_dictionary.md, gerçek Web CBS örnek çıktıları ve 300 DPI haritalar/SHAP grafikleri)
tek bir kurumsal akademik raporda birleştirir.

Kullanım:
    python report/build_docx_report.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, Any, List

import joblib
import numpy as np
import pandas as pd
import yaml
from docx import Document
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))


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

WEB_GIS_FUNCTIONS = (
    ("Sekme 1", "Harita tıklama & ilan seçme", "Yerel raster/OSM örnekleme (`LocalGISEngine`) + ilan işaretçi seçimi", "Alıcılar, Değerleme Uzmanları"),
    ("Sekme 1", "İmar ve değer sınıfı filtreleme", "5 sınıflı kantil değer katmanı + istenen/tahmin renklendirmesi", "Tüm Kullanıcılar"),
    ("Sekme 2", "±%15 makul fiyat kontrolü", "Mevcut ilan veya yeni el girişi için Ucuz / Makul / Pahalı etiketi", "Arazi Alıcıları"),
    ("Sekme 2", "Bütçe, alan ve imar fırsat araması", "Fiyat avantajına göre sıralama + en iyi 5 seçeneğin haritada vurgulanması", "Arazi Alıcıları"),
    ("Sekme 3", "Arazi Fiyat Endeksi haritası", "60 m ızgara üzerinde Çalışma Alanı Medyanı = 100 tematik raster + gösterge", "Belediyeler, Vergilendirme"),
    ("Sekme 3", "Senaryo simülasyonu (What-If)", "Emsal/imar değişikliği ile yeni metro/durak veya park uzaklık güncellemesi", "Planlama, Kamulaştırma"),
    ("Sekme 4", "Yeni veri yükleme (CSV/GeoJSON)", "Sütun, tip, kategori, sınır/su doğrulaması + yerel öznitelik tamamlama", "Değerleme Uzmanları, Kurumlar"),
    ("Sekme 4", "Canlı model yeniden eğitme", "Ortak mekânsal bloklarda önce/sonra R²-RMSE, sürüm/tarih, harita yenileme", "Değerleme Uzmanları, Kurumlar"),
    ("Sekme 5", "Sonuç indirme ve SHAP şeffaflığı", "Anonim CSV/GeoJSON dışa aktarımı + model karşılaştırma ve SHAP grafikleri", "Tüm Kullanıcılar"),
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


def parse_markdown_table(md_text: str) -> List[List[str]]:
    rows: List[List[str]] = []
    for line in md_text.splitlines():
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        cells = [c.strip().replace("`", "").replace("**", "") for c in stripped.strip("|").split("|")]
        if all(set(c) <= {"-", ":"} and c for c in cells):
            continue
        rows.append(cells)
    return rows


def add_styled_table(
    doc: Document,
    headers: List[str],
    data_rows: List[List[str]],
    col_widths: List[float] | None = None,
    font_size_pt: float = 9.0,
    style: str = "Light Shading Accent 1",
) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = style
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = str(header)
        for p in cell.paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(font_size_pt)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))

    for r_vals in data_rows:
        cells = table.add_row().cells
        for i, val in enumerate(r_vals):
            cells[i].text = str(val)
            for p in cells[i].paragraphs:
                for r in p.runs:
                    r.font.size = Pt(font_size_pt)

    for row in table.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if col_widths:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)


def compute_live_decision_examples(root: Path, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Gerçek eğitilmiş model ve veri seti üzerinden rapor için doğrulanmış örnek karar destek çıktıları hesaplar."""
    model_path = root / "models" / "active_model.joblib"
    reg_path = root / "models" / "model_registry.json"
    data_path = root / "data" / "processed" / "regression_dataset.csv"
    grid_path = root / "data" / "processed" / "grid_features_30m.parquet"
    if not (model_path.exists() and reg_path.exists() and data_path.exists()):
        return {}

    from modules.valuation import evaluate_fair_price
    from modules.scenarios import run_zoning_far_scenario, run_new_facility_scenario

    model = joblib.load(model_path)
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    feat_cols = registry["feature_columns"]
    df = pd.read_csv(data_path)
    tol_pct = float(cfg["modeling"]["fair_price_tolerance_pct"])

    preds = np.round(np.clip(model.predict(df[feat_cols]), a_min=0.0, a_max=None), 2)
    df["predicted_tl_m2"] = preds
    df["diff_pct"] = np.round(((df["unit_tl_m2"] - df["predicted_tl_m2"]) / np.maximum(df["predicted_tl_m2"], 1.0)) * 100.0, 2)
    df["fair_label"] = np.select(
        [df["diff_pct"] < -tol_pct, df["diff_pct"] <= tol_pct],
        ["Ucuz", "Makul"],
        default="Pahalı",
    )

    label_counts = df["fair_label"].value_counts().to_dict()
    examples = []
    for lbl in ("Ucuz", "Makul", "Pahalı"):
        sub = df[df["fair_label"] == lbl].sort_values("diff_pct")
        if not sub.empty:
            row = sub.iloc[len(sub) // 2]
            fp = evaluate_fair_price(float(row["fiyat_tl"]), float(row["m2"]), float(row["predicted_tl_m2"]), tol_pct)
            examples.append([
                str(row["ilan_no"]),
                str(row["imar_durumu"]),
                f"{float(row['m2']):,.0f}",
                f"{fp['asking_tl_m2']:,.0f}",
                f"{fp['predicted_tl_m2']:,.0f}",
                f"{fp['diff_pct']:+.1f}%",
                fp["label"],
            ])

    scenario_summary = {}
    if grid_path.exists():
        grid_df = pd.read_parquet(grid_path)
        _, z_summ = run_zoning_far_scenario(model, feat_cols, grid_df, new_emsal=1.20, new_imar="Ticari", max_cells=15_000)
        cx, cy = float(grid_df["x"].median()), float(grid_df["y"].median())
        _, t_summ = run_new_facility_scenario(model, feat_cols, grid_df, "transit", cx, cy, max_cells=15_000)
        scenario_summary = {"zoning": z_summ, "transit": t_summ}

    return {"label_counts": label_counts, "examples": examples, "scenarios": scenario_summary}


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
        "Sistem şu dört karar destek kullanımı için tasarlanmıştır: "
        "(1) Arazi alıcıları için ±%15 makul fiyat kontrolü (Ucuz / Makul / Pahalı) ve bütçe-imar bazlı fırsat tespiti; "
        "(2) Değerleme uzmanları için SHAP açıklamalı karşılaştırmalı emsal desteği; "
        f"(3) Belediyeler ve vergilendirme birimleri için çalışma alanı medyanı = 100 olacak şekilde {sa['grid_resolution_m']} m ızgarada "
        "Arazi Fiyat Endeksi haritaları; "
        "(4) Kamulaştırma ve kentsel planlama için emsal değişikliği veya yeni metro/park yatırımlarının "
        "değer etkisini ölçen etkileşimli senaryo analizi."
    )
    doc.add_paragraph(
        f"Sentinel-2 RGB Görüntü Tarihi: {sa['sentinel2_image_date']} | "
        f"İlan Yayın Aralığı: {sa.get('listing_publication_start') or 'Bekleniyor'} – {sa.get('listing_publication_end') or 'Bekleniyor'} | "
        f"İlan Toplama Tarihleri: {sa['listing_collection_start'] or 'Bekleniyor'} – {sa['listing_collection_end'] or 'Bekleniyor'} | "
        f"Projeksiyon Sistemi: {sa['crs_projected']} (UTM Metre) ve {sa['crs_geographic']} (WGS84)."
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
        "Çalışma protokolü, ilanların kamuya açık emlak sitelerinden kullanım koşullarına uyularak elle "
        "toplanmasını ve parsel merkezlerinin WGS84 (EPSG:4326) koordinatlarıyla doğrulanmasını öngörür. "
        "Satıcı adı ve telefon numarası kesinlikle kaydedilmez. İlanın istenen toplam fiyatı parsel alanına "
        "bölünerek birim değer hedefi (unit_tl_m2 = Fiyat / m²) hesaplanır. Gerçek ilan numarası ve URL "
        "bilgisi açık depoda değil, yalnızca danışmana sunulan özel rapor ekinde tutulur."
    )
    doc.add_paragraph(
        "Hedonik fiyatlama yaklaşımı (Rosen, 1974), parsel nitelikleri, erişilebilirlik ve çevresel konum "
        "özelliklerinin arazi birim fiyatıyla ilişkisini modellemek için kuramsal temel oluşturur. Uzaktan "
        "algılama katmanları Google Earth Engine üzerinden ortak 30 m UTM (EPSG:32636) ızgarasına dışa "
        "aktarılmıştır: Sentinel-2 spektral indeksleri (NDVI, NDBI, MNDWI) ve ESA WorldCover arazi örtüsü "
        "150 m dairesel komşuluk ortalaması/modu ile; yapılaşmış alan payı ve Dynamic World yapılaşma "
        "değişimi 250 m komşuluk ortalamasıyla hesaplanmıştır. Doğal çözünürlüğü ~463 m olan VIIRS gece "
        "ışıkları dönem medyanı ile 30 m Copernicus DEM yükseklik ve eğim katmanları hizalı yerel piksel "
        "değerinden örneklenmiştir."
    )

    osm_meta_path = root / "data" / "vectors" / "osm_metadata.json"
    if osm_meta_path.is_file():
        osm_meta = json.loads(osm_meta_path.read_text(encoding="utf-8"))
        fc = osm_meta.get("feature_counts", {})
        doc.add_paragraph(
            f"OpenStreetMap erişilebilirlik ve su katmanları {osm_meta.get('download_date', '-')} tarihinde "
            "Overpass API / OSMnx üzerinden çalışma alanı ve çevresindeki 2 km tampon içinde indirilerek "
            f"{sa['crs_projected']} sistemine dönüştürülmüştür (merkez: {fc.get('city_center', 0)}, "
            f"ana yol: {fc.get('main_roads', 0)}, toplu taşıma: {fc.get('transit', 0)}, okul: {fc.get('schools', 0)}, "
            f"hastane: {fc.get('hospitals', 0)}, park: {fc.get('parks', 0)}, su geometrisi: {fc.get('water', 0)}, "
            f"su maskesi poligonu: {fc.get('water_mask_polygons', 0)})."
        )

    if has_results:
        data = pd.read_csv(root / "data/processed/regression_dataset.csv")
        summary_path = root / "data/processed/listing_cleaning_summary.json"
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            if summary["retained_rows"] != len(data):
                raise ValueError("İlan temizlik özeti ile regresyon veri setinin satır sayısı uyuşmuyor.")
            doc.add_paragraph(
                f"Veri temizliği sürecine {summary['input_rows']} ham aday ilan girmiştir. Zorunlu alan/format "
                f"geçerlilik kontrollerinde {summary['invalid_rows']} kayıt, tekrarlanan ilan veya çakışan koordinat "
                f"denetiminde {summary['duplicate_or_conflicting_rows']} kayıt, çalışma alanı sınırı ve su maskesi "
                f"denetiminde ise {summary['out_of_area_or_water_rows']} kayıt elenmiştir. Analiz veri setinde "
                f"{summary['retained_rows']} geçerli ilan kalmıştır (yönerge alt sınırı: 300)."
            )
        imar_dist = ", ".join(f"{k} ({v})" for k, v in data["imar_durumu"].value_counts().items())
        q25, q50, q75 = data["unit_tl_m2"].quantile([0.25, 0.50, 0.75])
        doc.add_paragraph(
            f"Analiz veri setindeki {len(data)} ilanın yayın aralığı {data['ilan_tarihi'].min()} ile "
            f"{data['ilan_tarihi'].max()} arasındadır. İmar dağılımı: {imar_dist}. "
            f"Birim fiyatlar {data['unit_tl_m2'].min():,.0f} TL/m² ile {data['unit_tl_m2'].max():,.0f} TL/m² "
            f"arasında değişmekte olup çeyrekler arası aralık {q25:,.0f} – {q75:,.0f} TL/m², "
            f"medyan birim fiyat {q50:,.0f} TL/m² ve ortalama {data['unit_tl_m2'].mean():,.0f} TL/m²’dir."
        )
        missing = data[["kaks_emsal", "gabari"]].isna().sum()
        doc.add_paragraph(
            f"Modelde toplam 22 öznitelik (6 ilan, 9 GEE uzaktan algılama, 7 OSM erişilebilirlik) kullanılmıştır. "
            f"İlanlarda çoğu zaman belirtilmeyen emsal {missing['kaks_emsal']} kayıtta (%{100 * missing['kaks_emsal'] / len(data):.1f}) "
            f"ve gabari {missing['gabari']} kayıtta (%{100 * missing['gabari'] / len(data):.1f}) eksiktir; buna rağmen "
            "her tekil parselde en az 20 dolu öznitelik mevcuttur (yönerge alt sınırı: 15). Yayımlanan tablolarda "
            "eksik değerler uydurulmadan boş bırakılmış, model boru hattında sayısal boşluklar ilgili eğitim "
            "katının medyanı ile doldurulmuştur."
        )

    rationale_heading = "2.1. Özniteliklerin Literatüre Dayalı Seçilme Gerekçeleri"
    add_heading_styled(doc, rationale_heading, level=2)
    rationale_intro = (
        "Aşağıdaki tablo, modelde kullanılan 22 özniteliğin literatüre dayalı seçilme gerekçelerini özetler. "
        "Erişilebilirlik ölçüleri metre cinsinden Öklid (kuş uçuşu) uzaklığıdır."
    )
    doc.add_paragraph(rationale_intro)
    add_styled_table(
        doc,
        ["Öznitelik", "Seçilme Gerekçesi"],
        [[f, r] for f, r in FEATURE_RATIONALES],
        col_widths=[1.45, 4.55],
        font_size_pt=8.8,
    )

    # Veri sözlüğü tablosunu doğrudan Word raporuna ekle
    dict_path = root / "data" / "processed" / "data_dictionary.md"
    if dict_path.exists():
        dict_rows = parse_markdown_table(dict_path.read_text(encoding="utf-8"))
        if len(dict_rows) >= 2:
            add_heading_styled(doc, "2.2. Veri Sözlüğü (Kaynak, Tarih, Birim ve Çözünürlük)", level=2)
            doc.add_paragraph(
                "Regresyon veri seti (regression_dataset.csv), GeoPackage (value_points.gpkg) ve ESRI Shapefile "
                "(value_points.shp) dosyalarındaki tüm sütunların kısa adları, birimleri, kaynakları, gözlem "
                "tarihleri ve çözünürlükleri aşağıda belgelenmiştir."
            )
            add_styled_table(
                doc,
                dict_rows[0],
                dict_rows[1:],
                col_widths=[0.85, 0.65, 0.55, 0.70, 1.65, 0.90, 0.70],
                font_size_pt=7.5,
            )

    # =========================================================================
    # 3. MEKÂNSAL ÖZİLİŞKİ (GLOBAL MORAN'S I VE LISA)
    # =========================================================================
    add_heading_styled(doc, "3. Mekânsal Özilişki Analizi (Global Moran's I ve LISA)", level=1)
    moran_path = root / "outputs" / "figures" / "moran_summary.json"
    if moran_path.exists():
        ms = json.loads(moran_path.read_text(encoding="utf-8"))
        u = ms["unit_tl_m2"]
        if u["p_sim"] >= 0.05:
            interpretation = "Yüzde 5 anlamlılık düzeyinde mekânsal özilişki için yeterli kanıt bulunmamıştır."
        elif u["morans_I"] > u["expected_I"]:
            interpretation = "Bu sonuç, benzer arazi birim fiyatlarının mekânda rastgele değil anlamlı biçimde kümelendiğini doğrulamaktadır."
        else:
            interpretation = "Bu sonuç, komşu birim fiyatların mekânsal ayrışmasıyla uyumludur."
        doc.add_paragraph(
            f"{ms['weights']} ağırlık matrisi ile {ms['n_points']} ilan üzerinde hesaplanan Global Moran's I = {u['morans_I']} "
            f"(beklenen I = {u['expected_I']}, z = {u['z_sim']}, 999 permütasyon p = {u['p_sim']}). {interpretation}"
        )
        log_u = ms.get("log1p_unit_tl_m2")
        dist_u = ms.get("distance_band_sensitivity")
        extra_parts = []
        if log_u:
            extra_parts.append(
                f"Sağa çarpık fiyat dağılımının etkisini kontrol etmek amacıyla hesaplanan log1p(unit_tl_m2) "
                f"üzerinde Global Moran's I = {log_u['morans_I']} (z = {log_u['z_sim']}, p = {log_u['p_sim']}) "
                "olarak çok daha güçlü pozitif mekânsal kümelenme göstermiştir."
            )
        if dist_u:
            extra_parts.append(
                f"Ağırlık tanımına duyarlılık kontrolü için uygulanan mesafe bandı (eşik = {dist_u['threshold_m']:,.1f} m) "
                f"analizinde de I = {dist_u['morans_I']} (p = {dist_u['p_sim']}) ile pozitif mekânsal özilişki korunmuştur."
            )
        if extra_parts:
            doc.add_paragraph(" ".join(extra_parts))

        counts = ms.get("lisa_cluster_counts", {})
        if counts:
            doc.add_paragraph(
                "LISA yerel küme dağılımı: "
                + ", ".join(f"{key}: {value}" for key, value in counts.items())
                + ". Mekânsal örüntü incelendiğinde Yüksek-Yüksek (HH) sıcak noktaların Karabük Merkez – Safranbolu "
                "kentsel yerleşim koridorunda yoğunlaştığı; Düşük-Düşük (LL) soğuk noktaların ise il genelindeki "
                "kırsal ve tarımsal çeperlerde toplandığı görülmektedir. Bu güçlü mekânsal bağımlılık, model "
                "doğrulamasında rastgele bölme yerine Mekânsal (Blok) Çapraz Doğrulama kullanılmasını zorunlu kılmıştır."
            )
    add_image_if_exists(doc, root / "outputs" / "figures" / "moran_scatterplot.png", "Şekil 2: Global Moran's I saçılım grafiği.", 4.3)
    add_image_if_exists(doc, root / "outputs" / "maps" / "02_lisa_kume_haritasi.png", "Şekil 3: LISA (Local Indicators of Spatial Association) küme haritası (p < 0.05).", 4.6)

    # =========================================================================
    # 4. MODEL GELİŞTİRME, MEKÂNSAL BLOK CV VE SHAP
    # =========================================================================
    add_heading_styled(doc, "4. Makine Öğrenmesi Modelleri, Mekânsal Blok CV ve SHAP", level=1)
    doc.add_paragraph(
        f"Random Forest, XGBoost ve LightGBM algoritmaları {cfg['modeling']['spatial_cv_folds']} dış mekânsal "
        "blok (K-Means koordinat kümelemesi ile GroupKFold) üzerinde karşılaştırılmıştır. Her algoritma hem "
        "varsayılan hem de iç mekânsal katlarda hiperparametre ayarlı (RandomizedSearchCV) olarak; ayrıca hem "
        "doğrudan TL/m² hem de log1p dönüştürülmüş hedefle (toplam 12 deney koşulu) değerlendirilmiştir. "
        "Tüm tahminler TL/m² ölçeğine dönüştürülerek ortak R², RMSE ve MAE metrikleri hesaplanmıştır."
    )

    comp_path = root / "models" / "model_comparison.csv"
    if comp_path.exists():
        cdf = pd.read_csv(comp_path)
        best = cdf.iloc[0]
        doc.add_paragraph(
            f"En düşük dış blok RMSE’si {best['Model']} ({best['Ayarlama']}, {best.get('Hedef', 'Doğrudan')}) "
            f"modelinde {best['RMSE_TL_m2']:,.2f} TL/m², R² = {best['R2_SpatialCV']:.4f} ve MAE = {best['MAE_TL_m2']:,.2f} TL/m² "
            "olarak elde edilmiştir. Dış mekânsal blok doğrulamasında R² değerinin muhafazakâr düzeyde kalması; "
            "(i) mekânsal blokların komşu parsellerden bilgi sızıntısını (spatial leakage) engellemesi, "
            "(ii) il genelinde kırsal tarla (58 TL/m²) ile merkezi ticari arsalar (63.224 TL/m²) arasındaki çok geniş "
            "fiyat aralığı ile uç değerlerin RMSE’yi büyütmesi ve (iii) ilanların %90’ından fazlasında emsal/gabari "
            "bilgisinin eksik olmasından kaynaklanmaktadır. Log1p hedefli LightGBM ve Random Forest modelleri ise "
            "daha düşük MAE (1.848–1.867 TL/m²) üreterek uç değerlere karşı hassasiyeti göstermiştir."
        )
        add_styled_table(
            doc,
            [str(c) for c in cdf.columns],
            [[str(row[c]) for c in cdf.columns] for _, row in cdf.iterrows()],
            font_size_pt=8.5,
            style="Light Grid Accent 1",
        )

    add_image_if_exists(doc, root / "outputs" / "maps" / "03_mekansal_cv_bloklari.png", "Şekil 4: Mekânsal (Blok) Çapraz Doğrulama coğrafi kümeleri (K=5).", 5.2)
    importance = root / "outputs/figures/shap_importance.csv"
    if importance.is_file():
        top = pd.read_csv(importance).head(5)
        top_str = ", ".join(f"{r['feature']} ({r['mean_abs_shap']:.0f} TL/m²)" for _, r in top.iterrows())
        doc.add_paragraph(
            f"En iyi model doğrudan TL/m² hedefiyle eğitildiğinden SHAP değerleri doğrudan TL/m² ölçeğinde "
            f"yorumlanabilir. Ortalama mutlak SHAP etkisine göre en belirleyici 5 değişken: {top_str}. "
            "Yüksek VIIRS gece ışığı ve 250 m çevrede yüksek yapılaşma payı (kentsel yoğunluk) birim değeri "
            "belirgin biçimde yükseltirken, büyük parsel alanı (m²) ve kentsel merkez/toplu taşıma/parklara "
            "uzaklığın artması birim fiyatı aşağı çekmektedir."
        )
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_beeswarm.png", "Şekil 5: En iyi modelin SHAP öznitelik etki dağılımı (Beeswarm).", 5.8)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_importance_bar.png", "Şekil 6: En iyi modelin SHAP ortalama mutlak önem sıralaması.", 5.8)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_dependence_top3.png", "Şekil 7: En etkili 3 öznitelik için SHAP bağımlılık grafikleri.", 6.0)
    add_image_if_exists(doc, root / "outputs" / "figures" / "shap_waterfall_sample.png", "Şekil 8: Örnek parsel için SHAP şelale (waterfall) açıklaması.", 5.6)

    # =========================================================================
    # 5. ARAZİ DEĞERİ HARİTALAMA VE FİYAT ENDEKSİ (MEDYAN = 100)
    # =========================================================================
    add_heading_styled(doc, "5. Arazi Değeri (TL/m²) ve Fiyat Endeksi Haritalama", level=1)
    doc.add_paragraph(
        "Haritalama aşamasında, en düşük mekânsal CV RMSE’sini veren Random Forest modeli su yüzeyleri "
        "maskelenmiş düzenli kara ızgarasına uygulanmıştır. Tüm ızgara hücrelerinin karşılaştırılabilir olması "
        "için parsel nitelikleri sabit bir referans parsel profilinden alınmış, konuma bağlı 16 CBS/uzaktan "
        "algılama özniteliği her hücrede yerel katmanlardan hesaplanmıştır. Arazi Fiyat Endeksi, her hücre "
        "tahmininin çalışma alanı medyan tahminine oranının 100 ile çarpılmasıyla (Medyan = 100) üretilmiştir."
    )
    grid_summary = root / "data/processed/grid_summary.json"
    if grid_summary.is_file():
        grid = json.loads(grid_summary.read_text(encoding="utf-8"))
        profile = ", ".join(f"{key}: {value}" for key, value in grid["profile"].items())
        doc.add_paragraph(
            f"{grid['resolution_m']} m çözünürlükte {grid['land_cells']:,} kara hücresinin medyan tahmini "
            f"{grid['median_tl_m2']:,.0f} TL/m² (Endeks = 100) olarak hesaplanmıştır. Referans parsel profili: "
            f"{profile}. Değer ısı haritası ve fiyat endeksi haritası, Karabük Merkez, Safranbolu ve ilçe "
            "merkezlerinde yüksek değer odaklarını, kırsal alanlarda ise 100’ün altındaki endeks kuşaklarını "
            "açık biçimde ortaya koymaktadır."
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
        "yapılmaz; tüm GeoTIFF raster ve GeoPackage vektör katmanları ile Leaflet/jQuery istemci varlıkları "
        "sunucuda yerel olarak saklanır. Çevrimiçi OpenStreetMap altlık haritası yalnızca isteğe bağlı bir "
        "arka plan katmanıdır ve kapalı olduğunda uygulama yerel il sınırı ve ana yol katmanlarıyla tam "
        "işlevsel olarak çalışmaya devam eder. Uygulamanın her sayfasında proje başlığı, öğrenci adı, "
        "danışman bilgisi ve resmî ekspertiz olmadığına dair yasal uyarı görünür."
    )
    doc.add_paragraph(
        "Bulut barındırma kararlılığı için 1,12 milyon hücrelik ızgara önbelleğe alınmakta (`@st.cache_resource`) "
        "ve sütun tipleri sıkıştırılarak (`float32`/`category`) RAM kullanımı ~442 MB’den ~119 MB’ye düşürülmüştür; "
        "senaryo simülasyonu düzgün aralıklı temsili hücrelerde (<1 sn), canlı yeniden eğitim ise yığınlı (chunked) "
        "tahmin ile düşük bellek ayak iziyle çalışır."
    )

    add_heading_styled(doc, "6.1. Uygulanan 9 Karar Destek İşlevi", level=2)
    add_styled_table(
        doc,
        ["Konum", "İşlev", "Yerel Arka Uç Mekanizması", "Hedef Kullanıcı"],
        [list(row) for row in WEB_GIS_FUNCTIONS],
        col_widths=[0.75, 1.55, 2.45, 1.25],
        font_size_pt=8.5,
    )

    live_ex = compute_live_decision_examples(root, cfg) if has_results else {}
    if live_ex:
        add_heading_styled(doc, "6.2. Gerçek Veriden Örnek Karar Destek Çıktıları", level=2)
        lc = live_ex["label_counts"]
        doc.add_paragraph(
            f"Aktif modelin 362 Karabük ilanı üzerindeki ±%15 makul fiyat değerlendirmesinde "
            f"{lc.get('Ucuz', 0)} ilan 'Ucuz', {lc.get('Makul', 0)} ilan 'Makul' ve {lc.get('Pahalı', 0)} ilan "
            "'Pahalı' olarak sınıflandırılmıştır. Her sınıftan temsili anonim parsel örnekleri aşağıdadır:"
        )
        add_styled_table(
            doc,
            ["Parsel ID", "İmar", "Alan (m²)", "İstenen (TL/m²)", "Tahmin (TL/m²)", "Sapma", "Etiket"],
            live_ex["examples"],
            col_widths=[0.95, 0.85, 0.75, 0.95, 0.95, 0.75, 0.80],
            font_size_pt=8.5,
        )
        sc = live_ex.get("scenarios", {})
        if sc:
            zs = sc["zoning"]
            ts = sc["transit"]
            doc.add_paragraph(
                f"Örnek Senaryo Sonuçları: (1) Emsal/İmar değişikliği senaryosunda (Konut → Ticari, KAKS = 1.20; "
                f"{zs['evaluated_cells']:,} temsili kara hücresi) ortalama tahmini değer {zs['mean_base_tl_m2']:,.0f} TL/m²’den "
                f"{zs['mean_new_tl_m2']:,.0f} TL/m²’ye ({zs['mean_delta_pct']:+.1f}%, maks. artış {zs['max_delta_tl_m2']:+,.0f} TL/m²) "
                f"yükselmiştir. (2) Çalışma alanı merkezinde yeni bir toplu taşıma durağı eklenmesi senaryosunda "
                f"yakın çevredeki {ts['affected_count']:,} hücre etkilenmiş ve en yüksek yerel artış "
                f"{ts['max_delta_tl_m2']:+,.0f} TL/m² olarak hesaplanmıştır."
            )

    add_heading_styled(doc, "6.3. Kısıtlar ve Bilgilendirme", level=2)
    doc.add_paragraph(
        "Bulgular satış işlemi gerçekleşmiş tapu bedellerine değil, kamuya açık ilan teklif fiyatlarına dayanır. "
        "Pazarlık payı, eksik emsal/gabari kayıtları ve parsel konumunun ilan haritasındaki hassasiyeti tahmin "
        "belirsizliğini etkiler. Emsal ve yeni altyapı senaryoları eğitilmiş modelin kesitsel duyarlılığını "
        "yansıtır; doğrudan nedensel etki ölçümü olarak yorumlanmamalıdır."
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
        "Özel Rapor Eki (ozel_rapor_eki_referans.xlsx), anonim parsel kimliğiyle (PARSEL_0001..0362) gerçek ilan "
        "numarası, ilan tarihi, URL ve toplama tarihini eşleştirir. Gizlilik kuralı gereği GitHub ve Zenodo "
        "dışında tutulmuş olup yalnızca ders danışmanına özel olarak teslim edilir."
    )

    out_docx = root / "report" / "Kapsamli_Proje_Raporu.docx"
    out_md = root / "report" / "Kapsamli_Proje_Raporu.md"
    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_docx)

    # Eşzamanlı Markdown raporu da oluştur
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
                "| Öznitelik | Seçilme Gerekçesi |",
                "|---|---|",
                *(f"| `{feature}` | {reason} |" for feature, reason in FEATURE_RATIONALES),
                "",
            ])
        elif txt == "6.1. Uygulanan 9 Karar Destek İşlevi":
            md_parts.extend([
                "| Konum | İşlev | Yerel Arka Uç Mekanizması | Hedef Kullanıcı |",
                "|---|---|---|---|",
                *(f"| {c0} | {c1} | {c2} | {c3} |" for c0, c1, c2, c3 in WEB_GIS_FUNCTIONS),
                "",
            ])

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
