"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri
5 Adet Düzenli, Açıklamalı, Açık Repoda Hatasız Çalışan ve Çıktıları Kaydedilmiş
Jupyter Notebook (.ipynb) Üretici.

GitHub deposunda "Not defterleri ve kaynak kod" şartını eksiksiz karşılamak üzere
notebooks/ klasöründe 01'den 05'e kadar tüm analiz defterlerini oluşturur ve
çıktılar mevcutsa hücreleri çalıştırıp sonuçları (.ipynb içine) kaydeder.
"""

from __future__ import annotations

import ast
import base64
import io
import json
import sys
import types
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
import yaml
from PIL import Image as PILImage


class _NotebookImage:
    """IPython.display.Image uyumlu hafif sarıcı (Jupyter dışı çalıştırma için)."""

    def __init__(self, filename: str | Path | None = None, data: bytes | None = None):
        self.filename = str(filename) if filename is not None else None
        self.data = data


def _encode_png_thumbnail(path: Path, max_width: int = 1000) -> str:
    """GitHub'da hızlı ve net açılması için PNG görseli uygun genişlikte base64 kodlar."""
    with PILImage.open(path) as img:
        if img.width > max_width:
            ratio = max_width / float(img.width)
            img = img.resize((max_width, max(1, int(img.height * ratio))), PILImage.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def _format_display_output(obj: Any) -> Dict[str, Any]:
    if isinstance(obj, _NotebookImage):
        if obj.filename and Path(obj.filename).is_file():
            b64 = _encode_png_thumbnail(Path(obj.filename))
            return {
                "output_type": "display_data",
                "data": {"image/png": b64, "text/plain": [f"<Image: {Path(obj.filename).name}>"]},
                "metadata": {},
            }
        return {"output_type": "display_data", "data": {"text/plain": ["<Image>"]}, "metadata": {}}
    if isinstance(obj, pd.DataFrame):
        return {
            "output_type": "display_data",
            "data": {
                "text/plain": obj.to_string().splitlines(keepends=True),
                "text/html": obj.to_html(border=0).splitlines(keepends=True),
            },
            "metadata": {},
        }
    return {
        "output_type": "display_data",
        "data": {"text/plain": repr(obj).splitlines(keepends=True)},
        "metadata": {},
    }


def execute_notebook_cells(cells: List[Dict[str, Any]], cwd: Path) -> None:
    """Kod hücrelerini gerçek Python ortamında çalıştırır ve çıktılarını nbformat 4.5 biçiminde kaydeder."""
    collected_displays: List[Dict[str, Any]] = []

    def _display(*objs: Any) -> None:
        for obj in objs:
            collected_displays.append(_format_display_output(obj))

    fake_ipython = types.ModuleType("IPython")
    fake_display_mod = types.ModuleType("IPython.display")
    fake_display_mod.Image = _NotebookImage
    fake_display_mod.display = _display
    fake_ipython.display = fake_display_mod

    prev_ipython = sys.modules.get("IPython")
    prev_display = sys.modules.get("IPython.display")
    sys.modules["IPython"] = fake_ipython
    sys.modules["IPython.display"] = fake_display_mod

    namespace: Dict[str, Any] = {"__name__": "__main__", "display": _display}
    exec_count = 0
    import os
    old_cwd = Path.cwd()
    try:
        os.chdir(cwd)
        for cell in cells:
            if cell["cell_type"] != "code":
                continue
            exec_count += 1
            cell["execution_count"] = exec_count
            code = "".join(cell["source"])
            collected_displays.clear()
            stdout_buf = io.StringIO()
            outputs: List[Dict[str, Any]] = []

            tree = ast.parse(code, mode="exec")
            last_expr = None
            if tree.body and isinstance(tree.body[-1], ast.Expr):
                last_expr = ast.Expression(tree.body.pop().value)

            with redirect_stdout(stdout_buf):
                if tree.body:
                    exec(compile(tree, "<notebook>", "exec"), namespace)
                last_val = eval(compile(last_expr, "<notebook>", "eval"), namespace) if last_expr is not None else None

            out_text = stdout_buf.getvalue()
            if out_text:
                outputs.append({
                    "output_type": "stream",
                    "name": "stdout",
                    "text": out_text.splitlines(keepends=True),
                })
            outputs.extend(collected_displays)
            if last_val is not None:
                res_out = _format_display_output(last_val)
                res_out["output_type"] = "execute_result"
                res_out["execution_count"] = exec_count
                outputs.append(res_out)
            cell["outputs"] = outputs
    finally:
        os.chdir(old_cwd)
        if prev_ipython is None:
            sys.modules.pop("IPython", None)
        else:
            sys.modules["IPython"] = prev_ipython
        if prev_display is None:
            sys.modules.pop("IPython.display", None)
        else:
            sys.modules["IPython.display"] = prev_display


def make_notebook(cells_spec: List[Tuple[str, str]]) -> dict:
    cells = []
    for ctype, source in cells_spec:
        lines = [line + "\n" for line in source.strip().splitlines()]
        if lines:
            lines[-1] = lines[-1].rstrip("\n")
        cell: Dict[str, Any] = {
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


def generate_all_notebooks(root: Path, execute: bool = True) -> None:
    nb_dir = root / "notebooks"
    nb_dir.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load((root / "config" / "project_config.yaml").read_text(encoding="utf-8"))
    proj = cfg["project"]
    sa = cfg["study_area"]
    members = ", ".join(f"{m['name']} ({m['student_id']})" for m in cfg.get("team_members", []))
    res_m = sa["grid_resolution_m"]

    header_meta = (
        f"**{proj['course_code_primary']} / {proj['course_code_secondary']} {proj['course_name']} — {proj['university']}**  \n"
        f"**Öğrenci:** {members}  \n"
        f"**{proj['advisor']}**  \n"
        f"**Çalışma Alanı:** {sa['district']} / {sa['province']}"
    )

    notebooks = {
        "01_Veri_Temizleme_ve_Value_Points.ipynb": [
            ("markdown", (
                f"# 01 — Veri Temizleme, Gizlilik Ayrıştırması ve `value_points` Üretimi\n\n"
                f"{header_meta}\n\n"
                "Bu defter, elle toplanan 300+ satılık arsa ilanının temizlik özetini, anonimleştirilmiş `value_points.csv` "
                "katmanının doğrulamasını (`unit_tl_m2 = fiyat_tl / m2`, gizli alanların dışlanması) ve güncel Sentinel-2 RGB "
                "üzerinde çalışma alanı ilan dağılımını gösterir.\n\n"
                "> **Gizlilik Notu:** Ham ilan Excel dosyası ve gerçek İlan No / URL eşleştirmesi ders yönergesi gereği "
                "GitHub ve Zenodo'da yayımlanmaz; yalnızca özel rapor ekinde saklanır."
            )),
            ("code", (
                "from pathlib import Path\n"
                "import json, subprocess, sys\n"
                "import pandas as pd\n"
                "from IPython.display import Image, display\n\n"
                "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
                "RUN_RAW_CLEANING = False  # Yetkili ekip ham Excel'den yeniden üretmek için True yapabilir.\n"
                "raw_file = ROOT / 'data' / 'raw' / 'ilan_toplama_sablonu_guncel.xlsx'\n\n"
                "if RUN_RAW_CLEANING and raw_file.exists():\n"
                "    subprocess.run([sys.executable, str(ROOT / 'scripts' / '01_clean_and_value_points.py'), '--input', str(raw_file)], check=True)\n"
                "else:\n"
                "    print('Yayımlanan anonim işlenmiş çıktı doğrulanıyor (ham veri gizlilik kuralı gereği depo dışıdır).')"
            )),
            ("code", (
                "summary_path = ROOT / 'data' / 'processed' / 'listing_cleaning_summary.json'\n"
                "if summary_path.exists():\n"
                "    print('Temizlik Özeti:', json.dumps(json.loads(summary_path.read_text(encoding='utf-8')), ensure_ascii=False, indent=2))\n\n"
                "df = pd.read_csv(ROOT / 'data' / 'processed' / 'value_points.csv')\n"
                "max_diff = (df['unit_tl_m2'] - (df['fiyat_tl'] / df['m2'])).abs().max()\n"
                "forbidden = {'url', 'gercek_ilan_no', 'telefon', 'satici_adi'} & set(df.columns)\n"
                "print(f'Geçerli parsel sayısı: {len(df)} (Alt sınır: 300)')\n"
                "print(f'İlan yayın aralığı: {df[\"ilan_tarihi\"].min()} – {df[\"ilan_tarihi\"].max()}')\n"
                "print(f'Medyan birim fiyat: {df[\"unit_tl_m2\"].median():,.2f} TL/m² | Maks fiyat/m² farkı: {max_diff:.4f}')\n"
                "print(f'Yasak gizli sütun sayısı: {len(forbidden)}')\n"
                "print('\\nİmar Durumu Dağılımı:\\n', df['imar_durumu'].value_counts().to_string())\n"
                "df.head(5)"
            )),
            ("code", (
                "rgb_map = ROOT / 'outputs' / 'maps' / '01_calisma_alani_sentinel2_rgb.png'\n"
                "if rgb_map.exists():\n"
                "    display(Image(filename=str(rgb_map)))"
            )),
        ],
        "02_GEE_ve_OSM_Oznitelik_Muhendisligi.ipynb": [
            ("markdown", (
                f"# 02 — GEE Uzaktan Algılama ve OpenStreetMap Öznitelik Mühendisliği\n\n"
                f"{header_meta}\n\n"
                "Bu defter, yerel Google Earth Engine 30 m UTM rasterları ile OpenStreetMap erişilebilirlik "
                "katmanlarından üretilen **22 öznitelikli** mekânsal regresyon veri setini (`regression_dataset.csv`, "
                "`value_points.gpkg`, `value_points.shp`) ve `data_dictionary.md` sözlüğünü doğrular."
            )),
            ("code", (
                "from pathlib import Path\n"
                "import json, subprocess, sys\n"
                "import pandas as pd\n\n"
                "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
                "REBUILD_FEATURES = False  # Yerel raster ve OSM katmanlarından yeniden üretmek için True yapın.\n"
                "if REBUILD_FEATURES:\n"
                "    subprocess.run([sys.executable, str(ROOT / 'scripts' / '03_extract_all_features.py')], check=True)\n\n"
                "osm_meta = json.loads((ROOT / 'data' / 'vectors' / 'osm_metadata.json').read_text(encoding='utf-8'))\n"
                "print('OSM İndirme Tarihi:', osm_meta.get('download_date'), '| CRS:', osm_meta.get('crs_projected'))\n"
                "print('OSM Katman Sayıları:', osm_meta.get('feature_counts'))"
            )),
            ("code", (
                "reg_df = pd.read_csv(ROOT / 'data' / 'processed' / 'regression_dataset.csv')\n"
                "meta_cols = {'ilan_no', 'ilan_tarihi', 'latitude', 'longitude', 'x', 'y', 'fiyat_tl', 'unit_tl_m2'}\n"
                "feat_cols = [c for c in reg_df.columns if c not in meta_cols]\n"
                "non_null_row = reg_df[feat_cols].notna().sum(axis=1)\n"
                "print(f'Veri seti boyutu: {reg_df.shape} | Toplam öznitelik: {len(feat_cols)} (Alt sınır: 15)')\n"
                "print(f'Parsel başına dolu öznitelik: min={non_null_row.min()}, medyan={non_null_row.median():.0f}, maks={non_null_row.max()}')\n"
                "missing = reg_df[feat_cols].isna().sum()\n"
                "print('Eksik değerli sütunlar:', missing[missing > 0].to_dict())\n"
                "reg_df[feat_cols].describe().T[['count', 'mean', '50%', 'min', 'max']].round(2)"
            )),
        ],
        "03_Mekansal_Regresyon_MoranI_ve_LISA.ipynb": [
            ("markdown", (
                f"# 03 — Mekânsal Özilişki Analizi: Global Moran's I ve LISA Küme Haritası\n\n"
                f"{header_meta}\n\n"
                "Arazi birim değerinin (`unit_tl_m2` ve `log1p(unit_tl_m2)`) çalışma alanında mekânsal kümelenme "
                "gösterip göstermediğini `libpysal` (KNN k=8 ve mesafe bandı duyarlılığı) ile `esda` kullanarak test eder."
            )),
            ("code", (
                "from pathlib import Path\n"
                "import json, subprocess, sys\n"
                "from IPython.display import Image, display\n\n"
                "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
                "subprocess.run([sys.executable, str(ROOT / 'scripts' / '04_moran_and_lisa_analysis.py')], check=True)\n"
                "summary = json.loads((ROOT / 'outputs' / 'figures' / 'moran_summary.json').read_text(encoding='utf-8'))\n"
                "print(json.dumps(summary, ensure_ascii=False, indent=2))"
            )),
            ("code", (
                "display(Image(filename=str(ROOT / 'outputs' / 'figures' / 'moran_scatterplot.png')))\n"
                "display(Image(filename=str(ROOT / 'outputs' / 'maps' / '02_lisa_kume_haritasi.png')))"
            )),
        ],
        "04_ML_Modelleri_Mekansal_CV_ve_SHAP.ipynb": [
            ("markdown", (
                f"# 04 — Makine Öğrenmesi (RF, XGBoost, LightGBM), Mekânsal Blok CV ve SHAP\n\n"
                f"{header_meta}\n\n"
                "Üç makine öğrenmesi modelini (Random Forest, XGBoost, LightGBM) varsayılan ve hiperparametre ayarlı biçimde, "
                "doğrudan ve `log1p` hedefleriyle **5-katlı Mekânsal (Blok) Çapraz Doğrulama** (`R²`, `RMSE TL/m²`, `MAE TL/m²`) "
                "üzerinden karşılaştırır ve en iyi modeli **SHAP** ile açıklar."
            )),
            ("code", (
                "from pathlib import Path\n"
                "import json, subprocess, sys\n"
                "import pandas as pd\n"
                "from IPython.display import Image, display\n\n"
                "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
                "RETRAIN_MODELS = False  # Tüm 12 model koşulunu ve SHAP'ı baştan çalıştırmak için True yapın.\n"
                "if RETRAIN_MODELS:\n"
                "    subprocess.run([sys.executable, str(ROOT / 'scripts' / '05_train_tune_spatial_cv_shap.py')], check=True)\n\n"
                "comp = pd.read_csv(ROOT / 'models' / 'model_comparison.csv')\n"
                "reg = json.loads((ROOT / 'models' / 'model_registry.json').read_text(encoding='utf-8'))\n"
                "print('Aktif En İyi Model:', reg['history'][-1])\n"
                "comp"
            )),
            ("code", (
                "shap_imp = pd.read_csv(ROOT / 'outputs' / 'figures' / 'shap_importance.csv').head(10)\n"
                "print('En Etkili İlk 10 Öznitelik (Ortalama |SHAP|):')\n"
                "display(shap_imp.round(2))\n"
                "display(Image(filename=str(ROOT / 'outputs' / 'maps' / '03_mekansal_cv_bloklari.png')))\n"
                "display(Image(filename=str(ROOT / 'outputs' / 'figures' / 'shap_beeswarm.png')))\n"
                "display(Image(filename=str(ROOT / 'outputs' / 'figures' / 'shap_waterfall_sample.png')))"
            )),
        ],
        "05_Arazi_Degeri_ve_Fiyat_Endeksi_Haritalama.ipynb": [
            ("markdown", (
                f"# 05 — {res_m} m Düzenli Izgara Arazi Değeri (TL/m²) ve Fiyat Endeksi (Medyan = 100)\n\n"
                f"{header_meta}\n\n"
                f"En iyi performanslı modeli su yüzeyleri maskelenmiş **{res_m} m** düzenli ızgara üzerine uygulayarak "
                "Arazi Değeri Isı Haritasını (`TL/m²`) ve **Çalışma Alanı Medyanı = 100** Fiyat Endeksi Haritasını üretir.\n\n"
                f"> **Not:** Çıktı dosya adları (`grid_predictions_30m.tif`, `price_index_30m.tif`, `grid_features_30m.parquet`) "
                f"veri hattı uyumluluğu nedeniyle sabit bırakılmıştır; gerçek çözünürlük yapılandırma dosyasına göre **{res_m} m**'dir."
            )),
            ("code", (
                "from pathlib import Path\n"
                "import json, subprocess, sys\n"
                "from IPython.display import Image, display\n\n"
                "ROOT = Path.cwd().parent if Path.cwd().name == 'notebooks' else Path.cwd()\n"
                "REBUILD_GRID = False  # 1,12 milyon hücrelik ızgara tahminini yeniden üretmek için True yapın.\n"
                "if REBUILD_GRID:\n"
                "    subprocess.run([sys.executable, str(ROOT / 'scripts' / '06_generate_30m_value_maps.py')], check=True)\n\n"
                "grid_summary = json.loads((ROOT / 'data' / 'processed' / 'grid_summary.json').read_text(encoding='utf-8'))\n"
                "print(json.dumps(grid_summary, ensure_ascii=False, indent=2))"
            )),
            ("code", (
                "display(Image(filename=str(ROOT / 'outputs' / 'maps' / '04_arazi_degeri_isi_haritasi.png')))\n"
                "display(Image(filename=str(ROOT / 'outputs' / 'maps' / '05_arazi_fiyat_endeksi_haritasi.png')))"
            )),
        ],
    }

    has_outputs = (root / "data" / "processed" / "regression_dataset.csv").is_file()
    for fname, spec in notebooks.items():
        nb_obj = make_notebook(spec)
        if execute and has_outputs:
            execute_notebook_cells(nb_obj["cells"], cwd=nb_dir)
        out_path = nb_dir / fname
        out_path.write_text(json.dumps(nb_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        out_cnt = sum(len(c.get("outputs", [])) for c in nb_obj["cells"] if c["cell_type"] == "code")
        size_kb = out_path.stat().st_size / 1024
        print(f"[OK] Notebook oluşturuldu: {out_path.name} ({out_cnt} çıktı, {size_kb:.0f} KB)")


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    generate_all_notebooks(project_root, execute=True)
