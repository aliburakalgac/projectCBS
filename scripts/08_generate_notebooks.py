"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri
5 Adet Düzenli, Açıklamalı ve Tekrar Çalıştırılabilir Jupyter Notebook (.ipynb) Üretici.

GitHub deposunda "Not defterleri ve kaynak kod" şartını eksiksiz karşılamak üzere
notebooks/ klasöründe 01'den 05'e kadar tüm analiz defterlerini oluşturur.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple


def make_notebook(cells_spec: List[Tuple[str, str]]) -> dict:
    cells = []
    for ctype, source in cells_spec:
        lines = [line + "\n" for line in source.strip().splitlines()]
        if lines:
            lines[-1] = lines[-1].rstrip("\n")
        cell = {
            "cell_type": ctype,
            "metadata": {},
            "source": lines,
        }
        if ctype == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.13"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def generate_all_notebooks(root: Path) -> None:
    nb_dir = root / "notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)

    notebooks = {
        "01_Veri_Temizleme_ve_Value_Points.ipynb": [
            ("markdown", "# 01 — Veri Temizleme, Gizlilik Ayrıştırması ve `value_points` Üretimi\n\n**BSM419 / CME434 Coğrafi Bilgi Sistemleri — Karabük Üniversitesi**  \n**Danışman:** Dr. Öğr. Üyesi Sohaib K. M. Abujayyab\n\nÖnce OSM sınırını ve su maskesini hazırla. Bu defter, elle toplanan 300+ satılık arsa ilanını doğrular, birim fiyatı (`unit_tl_m2 = Fiyat / m²`) hesaplar, gerçek İlan No/URL bilgilerini GitHub dışı özel rapor ekine ayırır ve anonim `value_points.csv` ile `value_points.geojson` katmanlarını üretir."),
            ("code", "from pathlib import Path\nimport subprocess, sys\n\nROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nprint('Proje kökü:', ROOT)"),
            ("code", "subprocess.run([sys.executable, str(ROOT / 'scripts' / '01_clean_and_value_points.py')], check=True)"),
            ("code", "import pandas as pd\ndf = pd.read_csv(ROOT / 'data' / 'processed' / 'value_points.csv')\nprint('Temiz parsel sayısı:', len(df))\ndf.head()"),
        ],
        "02_GEE_ve_OSM_Oznitelik_Muhendisligi.ipynb": [
            ("markdown", "# 02 — GEE Uzaktan Algılama ve OpenStreetMap Öznitelik Mühendisliği\n\nBu defter, önceden hazırlanmış yerel OpenStreetMap katmanlarını Google Earth Engine'den dışa aktarılan 30 m rasterlarla birleştirerek en az 15 (20+) öznitelikli mekânsal regresyon veri setini ve `data_dictionary.md` sözlüğünü üretir."),
            ("code", "from pathlib import Path\nimport subprocess, sys\n\nROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nsubprocess.run([sys.executable, str(ROOT / 'scripts' / '03_extract_all_features.py')], check=True)"),
            ("code", "import pandas as pd\nreg_df = pd.read_csv(ROOT / 'data' / 'processed' / 'regression_dataset.csv')\nprint('Satır / Sütun:', reg_df.shape)\nreg_df.describe().T"),
        ],
        "03_Mekansal_Regresyon_MoranI_ve_LISA.ipynb": [
            ("markdown", "# 03 — Mekânsal Özilişki Analizi: Global Moran's I ve LISA Küme Haritası\n\nArazi birim değerinin (`unit_tl_m2`) çalışma alanında mekânsal kümelenme gösterip göstermediğini `libpysal` ve `esda` ile test eder."),
            ("code", "from pathlib import Path\nimport json, subprocess, sys\nfrom IPython.display import Image, display\n\nROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nsubprocess.run([sys.executable, str(ROOT / 'scripts' / '04_moran_and_lisa_analysis.py')], check=True)"),
            ("code", "summary = json.loads((ROOT / 'outputs' / 'figures' / 'moran_summary.json').read_text(encoding='utf-8'))\nprint(json.dumps(summary, ensure_ascii=False, indent=2))\ndisplay(Image(filename=str(ROOT / 'outputs' / 'maps' / '02_lisa_kume_haritasi.png')))"),
        ],
        "04_ML_Modelleri_Mekansal_CV_ve_SHAP.ipynb": [
            ("markdown", "# 04 — Makine Öğrenmesi (RF, XGBoost, LightGBM), Mekânsal Blok CV ve SHAP\n\nÜç makine öğrenmesi modelini varsayılan ve hiperparametre ayarlı biçimde **Mekânsal (Blok) Çapraz Doğrulama** ile `R²` ve `RMSE (TL/m²)` üzerinden karşılaştırır ve en iyi modeli **SHAP** ile açıklar."),
            ("code", "from pathlib import Path\nimport subprocess, sys\nimport pandas as pd\nfrom IPython.display import Image, display\n\nROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nsubprocess.run([sys.executable, str(ROOT / 'scripts' / '05_train_tune_spatial_cv_shap.py')], check=True)"),
            ("code", "comp = pd.read_csv(ROOT / 'models' / 'model_comparison.csv')\ndisplay(comp)\ndisplay(Image(filename=str(ROOT / 'outputs' / 'figures' / 'shap_beeswarm.png')))"),
        ],
        "05_Arazi_Degeri_ve_Fiyat_Endeksi_Haritalama.ipynb": [
            ("markdown", "# 05 — 30 m Düzenli Izgara Arazi Değeri (TL/m²) ve Fiyat Endeksi (Medyan = 100)\n\nEn iyi performanslı modeli su yüzeyleri maskelenmiş 30 m ızgara üzerine uygulayarak Arazi Değeri Isı Haritasını ve Medyan = 100 Fiyat Endeksi Haritasını üretir."),
            ("code", "from pathlib import Path\nimport subprocess, sys\nfrom IPython.display import Image, display\n\nROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\nsubprocess.run([sys.executable, str(ROOT / 'scripts' / '06_generate_30m_value_maps.py')], check=True)"),
            ("code", "display(Image(filename=str(ROOT / 'outputs' / 'maps' / '04_arazi_degeri_isi_haritasi.png')))\ndisplay(Image(filename=str(ROOT / 'outputs' / 'maps' / '05_arazi_fiyat_endeksi_haritasi.png')))"),
        ],
    }

    for fname, spec in notebooks.items():
        nb_obj = make_notebook(spec)
        out_path = nb_dir / fname
        out_path.write_text(json.dumps(nb_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[OK] Notebook oluşturuldu: {out_path.name}")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    generate_all_notebooks(project_root)
