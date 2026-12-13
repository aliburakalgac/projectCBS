"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri - Modül 0
Hata Önleyici, Açılır Listeli ve Formüllü Manuel İlan Toplama Şablonu Üretici.

Çıktı: data/raw/ilan_toplama_sablonu.xlsx
Not: data/raw/ klasörü .gitignore ile kilitlidir; bu dosya GitHub/Zenodo'ya yüklenmez.
"""

from pathlib import Path
import sys
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import FormulaRule

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.modules.listing_schema import LISTING_CATEGORIES


def build_template(output_path: Path, max_rows: int = 450) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    # =========================================================================
    # SAYFA 1: ILAN_VERISI (Ana Veri Giriş Sayfası)
    # =========================================================================
    ws = wb.active
    ws.title = "ILAN_VERISI"
    ws.views.sheetView[0].showGridLines = True

    # Stil tanımları
    warn_fill = PatternFill("solid", fgColor="B71C1C")
    warn_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    header_private_fill = PatternFill("solid", fgColor="6A1B9A")  # Mor: Sadece Özel Rapor Eki
    header_public_fill = PatternFill("solid", fgColor="1B5E20")   # Yeşil: Model & CBS Alanları
    header_calc_fill = PatternFill("solid", fgColor="0D47A1")     # Mavi: Otomatik Formül
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    sample_fill = PatternFill("solid", fgColor="F1F8E9")
    dup_fill = PatternFill("solid", fgColor="FFCDD2")
    dup_font = Font(name="Calibri", size=10, bold=True, color="B71C1C")

    thin_side = Side(style="thin", color="CFD8DC")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Satır 1: Gizlilik ve Etik Uyarı Bandı
    ws.merge_cells("A1:O1")
    ws["A1"] = (
        "DİKKAT (ZORUNLU KURALLAR): 1) İlanları ELLE toplayın (bot/scraping YASAK). "
        "2) SATICI ADI veya TELEFON NUMARASI KESİNLİKLE YAZMAYIN! "
        "3) Mor sütunlar (İlan No, URL) GitHub'a KONULMAZ, yalnızca Özel Rapor Ekinde kullanılır. "
        "4) En az 300 geçerli ilan (son ~2 ay) hedefleyin (önerilen: 330-350)."
    )
    ws["A1"].fill = warn_fill
    ws["A1"].font = warn_font
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 34

    # Satır 2: Sütun Başlıkları (Yönerge Sayfa 1-2 ile %100 uyumlu)
    columns = [
        ("gercek_ilan_no", 18, header_private_fill, "Sitedeki İlan No (Özel Ek)"),
        ("url", 36, header_private_fill, "İlanın Tam URL'si (Özel Ek)"),
        ("ilan_tarihi", 15, header_public_fill, "YYYY-AA-GG (Örn: 2026-11-15)"),
        ("toplama_tarihi", 16, header_public_fill, "YYYY-AA-GG (Veriyi girdiğiniz gün)"),
        ("imar_durumu", 18, header_public_fill, "Açılır listeden seçin"),
        ("m2", 12, header_public_fill, "Sayısal (Örn: 500)"),
        ("fiyat_tl", 16, header_public_fill, "Sayısal TL (Örn: 2500000)"),
        ("unit_tl_m2", 16, header_calc_fill, "OTOMATİK: Fiyat / m²"),
        ("kaks_emsal", 14, header_public_fill, "Sayısal (Örn: 0.30, Tarla=0)"),
        ("gabari", 14, header_public_fill, "Metre (Örn: 6.50, Serbest=-1)"),
        ("tapu_durumu", 18, header_public_fill, "Açılır listeden seçin"),
        ("kimden", 18, header_public_fill, "Açılır listeden seçin"),
        ("latitude", 14, header_public_fill, "Enlem WGS84 (Örn: 41.25012)"),
        ("longitude", 14, header_public_fill, "Boylam WGS84 (Örn: 32.69421)"),
        ("mahalle_not", 22, header_public_fill, "Mahalle adı / TKGM doğrulama notu"),
    ]

    ws.row_dimensions[2].height = 26
    for idx, (col_name, width, fill, _tip) in enumerate(columns, start=1):
        cell = ws.cell(row=2, column=idx, value=col_name)
        cell.fill = fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = cell_border
        ws.column_dimensions[get_column_letter(idx)].width = width

    # Satır 3: Örnek Satır (Kullanıcı ilk gerçek veriyi girerken siler veya üzerine yazar)
    sample_row = [
        "ORNEK_1234567890",
        "https://ornek-emlak-sitesi.com/ilan/1234567890",
        "2026-11-15",
        "2026-11-27",
        "Konut",
        500,
        2500000,
        "=IF(AND(ISNUMBER(F3),ISNUMBER(G3),F3>0),ROUND(G3/F3,2),\"\")",
        0.30,
        6.50,
        "Müstakil Tapulu",
        "Sahibinden",
        41.25012,
        32.69421,
        "Örnek satır - siliniz",
    ]
    for idx, val in enumerate(sample_row, start=1):
        c = ws.cell(row=3, column=idx, value=val)
        c.fill = sample_fill
        c.border = cell_border
        c.alignment = Alignment(horizontal="center" if idx not in (2, 15) else "left")

    # Satır 4..max_rows: Otomatik unit_tl_m2 formülü ve sayı biçimleri
    for r in range(4, max_rows + 1):
        ws.cell(
            row=r,
            column=8,
            value=f'=IF(AND(ISNUMBER(F{r}),ISNUMBER(G{r}),F{r}>0),ROUND(G{r}/F{r},2),"")',
        )
        ws.cell(row=r, column=6).number_format = "#,##0.00"
        ws.cell(row=r, column=7).number_format = "#,##0"
        ws.cell(row=r, column=8).number_format = "#,##0.00"
        ws.cell(row=r, column=9).number_format = "0.00"
        ws.cell(row=r, column=10).number_format = "0.00"
        ws.cell(row=r, column=13).number_format = "0.000000"
        ws.cell(row=r, column=14).number_format = "0.000000"

    # =========================================================================
    # AÇILIR LİSTELER (Data Validation - Standart Kategorik Değerler)
    # =========================================================================
    dv_imar = DataValidation(
        type="list",
        formula1='"' + ",".join(LISTING_CATEGORIES["imar_durumu"]) + '"',
        allow_blank=True,
    )
    dv_tapu = DataValidation(
        type="list",
        formula1='"' + ",".join(LISTING_CATEGORIES["tapu_durumu"]) + '"',
        allow_blank=True,
    )
    dv_kimden = DataValidation(
        type="list",
        formula1='"' + ",".join(LISTING_CATEGORIES["kimden"]) + '"',
        allow_blank=True,
    )

    ws.add_data_validation(dv_imar)
    ws.add_data_validation(dv_tapu)
    ws.add_data_validation(dv_kimden)

    dv_imar.add(f"E3:E{max_rows}")
    dv_tapu.add(f"K3:K{max_rows}")
    dv_kimden.add(f"L3:L{max_rows}")

    # Çift kayıt (Duplicate) uyarısı: gercek_ilan_no (A) ve url (B) sütunları
    ws.conditional_formatting.add(
        f"A3:A{max_rows}",
        FormulaRule(formula=[f'AND(A3<>"",COUNTIF($A$3:$A${max_rows},A3)>1)'], fill=dup_fill, font=dup_font),
    )
    ws.conditional_formatting.add(
        f"B3:B{max_rows}",
        FormulaRule(formula=[f'AND(B3<>"",COUNTIF($B$3:$B${max_rows},B3)>1)'], fill=dup_fill, font=dup_font),
    )

    # Başlık satırlarını dondur
    ws.freeze_panes = "A3"

    # =========================================================================
    # SAYFA 2: KULLANIM_KILAVUZU (Grup Üyeleri İçin Hızlı Rehber)
    # =========================================================================
    ws_guide = wb.create_sheet(title="KULLANIM_KILAVUZU")
    guide_rows = [
        ("BSM419 / CME434 Coğrafi Bilgi Sistemleri — Manuel İlan Toplama Kılavuzu", ""),
        ("", ""),
        ("Kural / Sütun", "Nasıl Doldurulmalı?"),
        ("1. Genel Hedef", "Seçilen ilçede son ~2 ay içinde yayımlanmış en az 300 (güvenli hedef: 330-350) 'Satılık Arsa / Tarla' ilanı toplayın."),
        ("2. Bot / Scraping Yasağı", "Tüm ilanlar herkese açık emlak sitelerinden ELLE toplanmalıdır. Otomatik çekme araçları kesinlikle yasaktır."),
        ("3. Kişisel Veri Yasağı", "Satıcı adı, soyadı veya telefon numarası HİÇBİR sütuna yazılmayacaktır."),
        ("4. gercek_ilan_no & url", "Mor sütunlar zorunludur ama GitHub/Zenodo'ya KONULMAZ. Otomatik betik bunları ayırıp sadece Özel Rapor Ekine koyacaktır. Aynı ilanı iki kez girerseniz hücre KIRMIZI yanar."),
        ("5. ilan_tarihi & toplama_tarihi", "YYYY-AA-GG formatında yazın (Örn: 2026-11-20). Çok eski (6 ay-1 yıl önceki) ilanları almayın."),
        ("6. m2 & fiyat_tl", "Sadece rakam yazın (TL veya m² metni eklemeyin). unit_tl_m2 (H sütunu) otomatik hesaplanır."),
        ("7. kaks_emsal & gabari", "Emsal sayısal yazılır (örn: 0.30, 1.20). Tarla/imarsız ise 0 yazın. Gabari metre olarak yazılır (örn: 6.50, 9.50). 'Serbest' yazıyorsa boş bırakın veya -1 yazın, 'Belirtilmemiş' ise boş bırakın."),
        ("8. latitude & longitude (ÇOK ÖNEMLİ)", "Parsel merkez koordinatını WGS84 (ondalık derece, nokta ile: 41.25012, 32.69421) olarak girin. İlanda Ada/Parsel varsa TKGM Parsel Sorgu (parselsorgu.tkgm.gov.tr) ile tam parsel merkezini alın. Yalnızca 'Mahalle yaklaşık konumu' dairesi gösteren belirsiz ilanları ATLAYIN!"),
        ("9. Örnek Satır (3. Satır)", "İlk gerçek ilanı girerken 3. satırdaki örnek kaydı silin veya üzerine yazın."),
    ]
    for r_idx, (col1, col2) in enumerate(guide_rows, start=1):
        c1 = ws_guide.cell(row=r_idx, column=1, value=col1)
        c2 = ws_guide.cell(row=r_idx, column=2, value=col2)
        if r_idx == 1:
            c1.font = Font(name="Calibri", size=14, bold=True, color="1B5E20")
        elif r_idx == 3:
            c1.font = header_font
            c2.font = header_font
            c1.fill = header_public_fill
            c2.fill = header_public_fill
        else:
            c1.font = Font(name="Calibri", size=11, bold=True)
            c2.font = Font(name="Calibri", size=11)
        c2.alignment = Alignment(wrap_text=True, vertical="top")
    ws_guide.column_dimensions["A"].width = 32
    ws_guide.column_dimensions["B"].width = 95

    wb.save(output_path)
    print(f"[OK] Akıllı ilan toplama şablonu oluşturuldu: {output_path}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    out_file = project_root / "data" / "raw" / "ilan_toplama_sablonu.xlsx"
    build_template(out_file)
