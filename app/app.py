"""
BSM419 / CME434 Coğrafi Bilgi Sistemleri — Final Projesi
Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi
(%100 Bağımsız Yerel Arka Uçlu Streamlit + Folium Web CBS Uygulaması)

Çalıştırma:
    streamlit run app/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import folium
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from modules.branding import render_branding_and_controls, render_footer_note
from modules.local_gis import LocalGISEngine
from modules.valuation import (
    assign_value_classes,
    evaluate_fair_price,
    predict_single,
    search_best_value_listings,
)
from modules.scenarios import run_new_facility_scenario, run_zoning_far_scenario
from modules.upload_retrain import (
    parse_uploaded_file,
    retrain_active_model,
    validate_and_enrich_upload,
)
from modules.map_views import (
    add_listings_layer,
    add_price_index_layer,
    add_scenario_delta_layer,
    create_base_map,
)


st.set_page_config(
    page_title="CBS & ML Arsa Değerleme Karar Destek Sistemi",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_resource
def load_gis_engine(crs_geo: str, crs_proj: str) -> LocalGISEngine:
    return LocalGISEngine(PROJECT_ROOT, crs_geo=crs_geo, crs_proj=crs_proj)


def _compact_grid_dtypes(grid_df: pd.DataFrame | None) -> pd.DataFrame | None:
    """Büyük ızgara tablosunun RAM kullanımını düşürmek için sütun tiplerini sıkıştırır."""
    if grid_df is None or grid_df.empty:
        return grid_df
    compact = grid_df.copy()
    for col in compact.columns:
        if col in {"row", "col"}:
            compact[col] = compact[col].astype(np.int32)
        elif pd.api.types.is_float_dtype(compact[col]):
            compact[col] = compact[col].astype(np.float32)
        elif pd.api.types.is_object_dtype(compact[col]) or pd.api.types.is_string_dtype(compact[col]):
            compact[col] = compact[col].astype("category")
    return compact


@st.cache_resource
def load_runtime_assets():
    model_path = PROJECT_ROOT / "models" / "active_model.joblib"
    reg_path = PROJECT_ROOT / "models" / "model_registry.json"
    base_data_path = PROJECT_ROOT / "data" / "processed" / "regression_dataset.csv"
    grid_path = PROJECT_ROOT / "data" / "processed" / "grid_features_30m.parquet"

    if not (model_path.exists() and reg_path.exists() and base_data_path.exists()):
        return None, None, None, None

    model = joblib.load(model_path)
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    df = pd.read_csv(base_data_path)
    grid_df = _compact_grid_dtypes(pd.read_parquet(grid_path)) if grid_path.exists() else None
    return model, registry, df, grid_df


def main() -> None:
    cfg, use_online_basemap = render_branding_and_controls()
    gis = load_gis_engine(cfg["study_area"]["crs_geographic"], cfg["study_area"]["crs_projected"])
    model, registry, baseline, grid_df = load_runtime_assets()
    df = baseline

    if model is None or df is None or registry is None or grid_df is None or grid_df.empty or gis.boundary_union_wgs84 is None:
        st.warning(
            "Eğitilmiş model veya işlenmiş veri seti henüz oluşturulmamış. "
            "Yerel katmanlar hazır olduğunda `python scripts/prepare_final.py run` ile çıktıları üretip uygulamayı yeniden başlatın."
        )
        st.stop()

    runtime = st.session_state.get("valuation_runtime")
    if runtime:
        model, registry, df, grid_df = (runtime[key] for key in ("model", "registry", "data", "grid"))
    feat_cols = registry["feature_columns"]
    tol_pct = float(cfg["modeling"]["fair_price_tolerance_pct"])
    center = gis.get_map_center()

    # İlanlar için mevcut modelle tahmin, makul fiyat ve değer sınıfı hesapla
    df = df.copy()
    df["predicted_tl_m2"] = np.round(np.clip(model.predict(df[feat_cols]), a_min=0.0, a_max=None), 2)
    median_tl_m2 = (
        float(grid_df["predicted_tl_m2"].median())
        if grid_df is not None and "predicted_tl_m2" in grid_df.columns
        else float(df["predicted_tl_m2"].median())
    )
    df["price_index"] = np.round((df["predicted_tl_m2"] / median_tl_m2) * 100.0, 1)
    df["diff_pct"] = np.round(((df["unit_tl_m2"] - df["predicted_tl_m2"]) / df["predicted_tl_m2"]) * 100.0, 2)
    df["fair_label"] = np.select(
        [df["diff_pct"] < -tol_pct, df["diff_pct"] <= tol_pct],
        ["Ucuz", "Makul"],
        default="Pahalı",
    )
    df["value_class"] = assign_value_classes(df["predicted_tl_m2"])

    active_info = registry["history"][-1]
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Aktif Model Sürümü", active_info["version"])
    k2.metric("Mekânsal CV R² / RMSE", f"{active_info['r2_spatial_cv']:.3f} | {active_info['rmse_tl_m2']:,.0f} TL/m²")
    k3.metric("Kayıtlı Parsel Sayısı", f"{len(df):,}")
    k4.metric("Çalışma Alanı Medyanı (Endeks=100)", f"{median_tl_m2:,.0f} TL/m²")

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "1. Harita & Konum Sorgulama",
        "2. Makul Fiyat & Fırsat Arama",
        "3. Fiyat Endeksi & Senaryo Analizi",
        "4. Veri Yükle & Modeli Güncelle",
        "5. Dışa Aktarım & Model Açıklaması (SHAP)",
    ])

    # =========================================================================
    # SEKME 1: Haritada Konum Tıklama, İlan Ayrıntıları ve Filtreleme
    # =========================================================================
    with tab1:
        st.subheader("Haritada Herhangi Bir Konumu Sorgula & İlanları Filtrele")
        c_filt, c_map = st.columns([1, 2.3])

        with c_filt:
            st.markdown("#### Katman Filtreleri")
            imar_opts = sorted(df["imar_durumu"].dropna().unique().tolist())
            sel_imar = st.multiselect("İmar Durumu", imar_opts, default=imar_opts, key="t1_imar")
            cls_opts = ["Çok Düşük", "Düşük", "Orta", "Yüksek", "Çok Yüksek"]
            sel_cls = st.multiselect("Değer Sınıfı", cls_opts, default=cls_opts, key="t1_cls")

            st.divider()
            st.markdown("#### Haritada Boş Konuma Tıklama Varsayımları")
            q_imar = st.selectbox("Varsayılan İmar", imar_opts, key="q_imar")
            q_m2 = st.number_input("Parsel Alanı (m²)", min_value=50.0, max_value=100000.0, value=500.0, step=50.0)
            q_emsal = st.number_input("KAKS (Emsal)", min_value=0.0, max_value=5.0, value=0.30, step=0.05)
            q_gabari = st.number_input("Gabari (m)", min_value=0.0, max_value=50.0, value=6.50, step=0.5)
            tapu_opts = sorted(df["tapu_durumu"].dropna().unique().tolist())
            q_tapu = st.selectbox("Tapu Durumu", tapu_opts, key="q_tapu")
            kimden_opts = sorted(df["kimden"].dropna().unique().tolist())
            q_kimden = st.selectbox("Kimden", kimden_opts, key="q_kimden")

        filt_df = df[df["imar_durumu"].isin(sel_imar) & df["value_class"].isin(sel_cls)].reset_index(drop=True)

        with c_map:
            m1 = create_base_map(center, zoom=12, use_online_basemap=use_online_basemap, root=PROJECT_ROOT)
            show_prediction = st.toggle("Noktaları tahmini birim değere göre renklendir", value=True)
            add_listings_layer(m1, filt_df, predicted=show_prediction)
            folium.LayerControl().add_to(m1)
            map_out = st_folium(m1, height=520, width=None, key="map_tab1")

            if map_out and map_out.get("last_clicked"):
                clat = float(map_out["last_clicked"]["lat"])
                clon = float(map_out["last_clicked"]["lng"])
                obj_clicked = map_out.get("last_object_clicked")
                matched_listing = None
                if obj_clicked and len(filt_df) > 0:
                    olat, olon = float(obj_clicked["lat"]), float(obj_clicked["lng"])
                    if abs(olat - clat) < 1e-4 and abs(olon - clon) < 1e-4:
                        dists = (filt_df["latitude"] - olat).abs() + (filt_df["longitude"] - olon).abs()
                        best_idx = dists.idxmin()
                        if dists.loc[best_idx] < 2e-4:
                            matched_listing = filt_df.loc[best_idx]

                if matched_listing is not None:
                    st.info(
                        f"**Seçilen İlan ({matched_listing['ilan_no']})** — "
                        f"İmar: **{matched_listing['imar_durumu']}** | Alan: **{matched_listing['m2']:,.0f} m²** | "
                        f"İstenen: **{matched_listing['unit_tl_m2']:,.0f} TL/m²** | "
                        f"Model Tahmini: **{matched_listing['predicted_tl_m2']:,.0f} TL/m²** | "
                        f"Fiyat Endeksi: **{matched_listing['price_index']:.1f}** | "
                        f"Durum: **{matched_listing['fair_label']}**"
                    )
                elif not gis.is_inside_study_area(clat, clon):
                    st.warning("Çalışma alanı içinde bir kara konumu seçin.")
                else:
                    local_f = gis.extract_point_features(clat, clon)
                    local_f.update({
                        "imar_durumu": q_imar, "m2": q_m2, "kaks_emsal": q_emsal,
                        "gabari": q_gabari, "tapu_durumu": q_tapu, "kimden": q_kimden,
                    })
                    res = predict_single(model, feat_cols, local_f, median_tl_m2)
                    st.success(
                        f"**Tıklanan Konum ({clat:.5f}, {clon:.5f})** -> "
                        f"Tahmini Birim Değer: **{res['predicted_tl_m2']:,.0f} TL/m²** | "
                        f"Toplam Değer ({q_m2:,.0f} m²): **{res['predicted_total_tl']:,.0f} TL** | "
                        f"Fiyat Endeksi: **{res['price_index']:.1f}** (Medyan=100)"
                    )
                    with st.expander("Bu Nokta İçin Yerel Katmanlardan Hesaplanan CBS/GEE Öznitelikleri"):
                        st.json(local_f)

    # =========================================================================
    # SEKME 2: Alıcılar İçin Makul Fiyat Kontrolü (±%15) & Bütçe/Alan Araması
    # =========================================================================
    with tab2:
        col_fair, col_search = st.columns(2)

        with col_fair:
            st.subheader("Alıcılar İçin Makul Fiyat Kontrolü (±%15)")
            mode = st.radio("Giriş Yöntemi", ["Mevcut İlan Seç", "Yeni İlan Bilgisi Gir"], horizontal=True)

            if mode == "Mevcut İlan Seç":
                pick_id = st.selectbox("İlan Seçin", df["ilan_no"].tolist())
                row = df[df["ilan_no"] == pick_id].iloc[0]
                fp = evaluate_fair_price(float(row["fiyat_tl"]), float(row["m2"]), float(row["predicted_tl_m2"]), tol_pct)
                st.markdown(f"<h3 style='color:{fp['color']};margin:0.2rem 0;'>{fp['badge']}</h3>", unsafe_allow_html=True)
                st.write(f"- **İstenen Birim Fiyat:** {fp['asking_tl_m2']:,.0f} TL/m² (Toplam: {row['fiyat_tl']:,.0f} TL)")
                st.write(f"- **Model Tahmini:** {fp['predicted_tl_m2']:,.0f} TL/m² (Toplam: {fp['predicted_total_tl']:,.0f} TL)")
                st.write(f"- **Sapma:** `{fp['diff_pct']:+.2f}%` ({fp['diff_total_tl']:+,.0f} TL)")
            else:
                lat_in = st.number_input("Enlem (Latitude)", value=center[0], format="%.6f")
                lon_in = st.number_input("Boylam (Longitude)", value=center[1], format="%.6f")
                imar_in = st.selectbox("İmar Durumu", sorted(df["imar_durumu"].dropna().unique().tolist()), key="fp_imar")
                m2_in = st.number_input("Alan (m²)", min_value=50.0, value=500.0, step=50.0, key="fp_m2")
                emsal_in = st.number_input("KAKS (Emsal)", min_value=0.0, max_value=5.0, value=0.30, step=0.05, key="fp_emsal")
                ask_tl = st.number_input("İstenen Toplam Fiyat (TL)", min_value=10000.0, value=2500000.0, step=100000.0)
                calculate = st.button("Makul Fiyatı Hesapla", type="primary")
                if calculate and not gis.is_inside_study_area(lat_in, lon_in):
                    st.warning("Koordinatlar çalışma alanı içinde olmalıdır.")
                elif calculate:
                    lf = gis.extract_point_features(lat_in, lon_in)
                    lf.update({
                        "imar_durumu": imar_in, "m2": m2_in, "kaks_emsal": emsal_in,
                        "gabari": float(df["gabari"].median()),
                        "tapu_durumu": df["tapu_durumu"].mode().iloc[0],
                        "kimden": df["kimden"].mode().iloc[0],
                    })
                    pred_info = predict_single(model, feat_cols, lf, median_tl_m2)
                    fp = evaluate_fair_price(ask_tl, m2_in, pred_info["predicted_tl_m2"], tol_pct)
                    st.markdown(f"<h3 style='color:{fp['color']};margin:0.2rem 0;'>{fp['badge']}</h3>", unsafe_allow_html=True)
                    st.write(f"- **İstenen:** {fp['asking_tl_m2']:,.0f} TL/m² | **Tahmin:** {fp['predicted_tl_m2']:,.0f} TL/m² | **Sapma:** `{fp['diff_pct']:+.2f}%`")

        with col_search:
            st.subheader("Bütçe, Alan ve İmara Göre En Uygun Değerli İlanlar")
            max_b = float(df["fiyat_tl"].max())
            budget = st.number_input("Maksimum bütçe (TL)", min_value=0.0, value=max_b, step=10000.0)
            area_low, area_high = float(df["m2"].min()), float(df["m2"].max())
            min_a, max_a = area_low, area_high
            if area_low < area_high:
                min_a, max_a = st.slider("Alan aralığı (m²)", area_low, area_high, (area_low, area_high))
            imar_s = st.multiselect("İmar Durumu Filtresi", sorted(df["imar_durumu"].dropna().unique().tolist()), default=sorted(df["imar_durumu"].dropna().unique().tolist()), key="s_imar")

            best_df = search_best_value_listings(df, budget, min_a, max_a, imar_s)
            st.write(f"Kriterlere uyan **{len(best_df)}** ilan bulundu (fiyat avantajına göre en iyiden sıralı):")
            st.dataframe(
                best_df[["ilan_no", "imar_durumu", "m2", "fiyat_tl", "unit_tl_m2", "predicted_tl_m2", "diff_pct", "fair_label"]].head(15),
                width="stretch",
                height=240,
            )
            m2 = create_base_map(center, zoom=12, use_online_basemap=use_online_basemap, root=PROJECT_ROOT)
            add_listings_layer(m2, best_df, highlight_top_n=5)
            st_folium(m2, height=300, width=None, key="map_tab2")

    # =========================================================================
    # SEKME 3: Arazi Fiyat Endeksi Haritası (Medyan=100) & Senaryo Analizi
    # =========================================================================
    with tab3:
        st.subheader("Arazi Fiyat Endeksi Haritası (Medyan = 100) ve Planlama Senaryoları")
        c_idx, c_sc = st.columns([1.2, 1.2])

        with c_idx:
            st.markdown("#### Arazi Fiyat Endeksi (Çalışma Alanı Medyanı = 100)")
            study = cfg["study_area"]
            views = [f"{study['grid_resolution_m']} m Düzenli Izgara"]
            if (PROJECT_ROOT / "data/vectors/neighborhood_index.gpkg").is_file():
                views.append("Mahalle Bazlı Poligon")
            idx_mode = st.radio("Görünüm", views, horizontal=True)
            m3 = create_base_map(center, zoom=12, use_online_basemap=use_online_basemap, root=PROJECT_ROOT)
            if grid_df is not None:
                apply_filters = st.checkbox("İmar ve değer sınıfı filtrelerini endekse uygula")
                visible = None
                if apply_filters:
                    visible = grid_df.imar_durumu.isin(sel_imar) & assign_value_classes(grid_df.predicted_tl_m2).isin(sel_cls)
                    if not visible.any():
                        st.info("Seçilen filtrelere uyan referans ızgara hücresi yok.")
                add_price_index_layer(
                    m3, grid_df, PROJECT_ROOT, study["crs_projected"], study["grid_resolution_m"],
                    mode="neighborhood" if "Mahalle" in idx_mode else "grid", visible=visible,
                )
            folium.LayerControl().add_to(m3)
            m3_out = st_folium(m3, height=450, width=None, key="map_tab3_index")

        with c_sc:
            st.markdown("#### Senaryo Çalıştırıcı (Emsal / Yeni Metro / Yeni Park)")
            sc_type = st.selectbox(
                "Senaryo Türü Seçin",
                ["Emsal / İmar Değişikliği", "Yeni Metro / Toplu Taşıma İstasyonu Ekle", "Yeni Park / Yeşil Alan Ekle"],
            )
            sc_base = grid_df
            st.caption("Büyük il ızgaralarında senaryo özeti düzgün aralıklı temsili kara hücreleri (en fazla 25.000 hücre) üzerinde hesaplanır.")

            if sc_type == "Emsal / İmar Değişikliği":
                new_emsal = st.slider("Yeni KAKS (Emsal)", 0.0, 3.0, 1.20, 0.10)
                new_imar = st.selectbox("Yeni İmar Durumu", ["Değiştirme"] + sorted(df["imar_durumu"].dropna().unique().tolist()))
                if st.button("Emsal/İmar Senaryosunu Çalıştır", type="primary"):
                    delta_df, summ = run_zoning_far_scenario(
                        model, feat_cols, sc_base, new_emsal, None if new_imar == "Değiştirme" else new_imar
                    )
                    st.session_state["last_scenario_df"] = delta_df
                    st.session_state["last_scenario_summary"] = summ
                    st.session_state["last_scenario_pt"] = None
            else:
                clicked_lat = float(m3_out["last_clicked"]["lat"]) if (m3_out and m3_out.get("last_clicked")) else center[0]
                clicked_lon = float(m3_out["last_clicked"]["lng"]) if (m3_out and m3_out.get("last_clicked")) else center[1]
                st.caption("Soldaki Fiyat Endeksi haritasında bir noktaya tıklayın veya koordinat girin:")
                f_lat = st.number_input("Yeni Tesis Enlemi", value=clicked_lat, format="%.6f", key="sc_lat")
                f_lon = st.number_input("Yeni Tesis Boylamı", value=clicked_lon, format="%.6f", key="sc_lon")
                run_facility = st.button("Altyapı Yatırım Senaryosunu Çalıştır", type="primary")
                if run_facility and not gis.is_inside_study_area(f_lat, f_lon):
                    st.warning("Tesis konumu çalışma alanı içinde olmalıdır.")
                elif run_facility:
                    fx, fy = gis.latlon_to_xy(f_lat, f_lon)
                    ftype = "transit" if "Metro" in sc_type else "park"
                    delta_df, summ = run_new_facility_scenario(model, feat_cols, sc_base, ftype, fx, fy)
                    st.session_state["last_scenario_df"] = delta_df
                    st.session_state["last_scenario_summary"] = summ
                    st.session_state["last_scenario_pt"] = (f_lat, f_lon)

            if "last_scenario_summary" in st.session_state:
                summ = st.session_state["last_scenario_summary"]
                s1, s2, s3 = st.columns(3)
                s1.metric("Ortalama Eski Değer", f"{summ['mean_base_tl_m2']:,.0f} TL/m²")
                s2.metric("Ortalama Yeni Değer", f"{summ['mean_new_tl_m2']:,.0f} TL/m²", f"{summ['mean_delta_pct']:+.1f}%")
                s3.metric("Maksimum Değer Artışı", f"{summ['max_delta_tl_m2']:+,.0f} TL/m²")

                m_sc = create_base_map(center, zoom=12, use_online_basemap=use_online_basemap, root=PROJECT_ROOT)
                add_scenario_delta_layer(m_sc, st.session_state["last_scenario_df"], st.session_state.get("last_scenario_pt"))
                st_folium(m_sc, height=340, width=None, key="map_tab3_scenario")

    # =========================================================================
    # SEKME 4: Yeni Veri Yükleme (Doğrulamalı) & Canlı Model Güncelleme
    # =========================================================================
    with tab4:
        st.subheader("Yeni Veri Yükleme ve Modeli Yeniden Eğitme (Canlı Güncelleme)")
        t_col1, t_col2 = st.columns(2)
        csv_tpl = PROJECT_ROOT / "templates" / "yeni_ilan_sablonu.csv"
        gj_tpl = PROJECT_ROOT / "templates" / "yeni_ilan_sablonu.geojson"
        if csv_tpl.exists():
            t_col1.download_button("Örnek CSV Şablonunu İndir", csv_tpl.read_bytes(), "yeni_ilan_sablonu.csv", "text/csv")
        if gj_tpl.exists():
            t_col2.download_button("Örnek GeoJSON Şablonunu İndir", gj_tpl.read_bytes(), "yeni_ilan_sablonu.geojson", "application/geo+json")

        uploaded = st.file_uploader("Şablona uygun CSV veya GeoJSON yükleyin", type=["csv", "geojson", "json"])
        if uploaded is not None:
            raw_df, parse_errs = parse_uploaded_file(uploaded.getvalue(), uploaded.name)
            if parse_errs:
                for e in parse_errs:
                    st.error(e)
            else:
                enriched_df, val_errs, val_warns = validate_and_enrich_upload(raw_df, gis, feat_cols)
                for w in val_warns:
                    st.warning(w)
                if val_errs:
                    for e in val_errs:
                        st.error(f"Doğrulama Hatası: {e}")
                else:
                    st.success(f"{len(enriched_df)} yeni ilan tüm sütun ve ilçe sınırı koordinat doğrulamalarından geçti.")
                    st.dataframe(enriched_df.head(10), width="stretch")

                    if st.button("Yüklenen Verilerle Modeli Yeniden Eğit ve Haritaları Güncelle", type="primary"):
                        try:
                            with st.spinner("Model ve fiyat endeksi güncelleniyor…"):
                                updated = retrain_active_model(
                                    baseline, df, enriched_df, model, registry, grid_df,
                                    random_state=cfg["modeling"]["random_state"],
                                    n_splits=cfg["modeling"]["spatial_cv_folds"],
                                )
                        except ValueError as exc:
                            st.error(str(exc))
                        else:
                            st.session_state["valuation_runtime"] = updated
                            for key in ("last_scenario_df", "last_scenario_summary", "last_scenario_pt"):
                                st.session_state.pop(key, None)
                            st.rerun()

        st.caption("Model güncellemeleri bu oturuma uygulanır.")
        if runtime:
            st.markdown("#### Ortak kontrol bloklarında önceki ve güncellenmiş model")
            comparison = pd.DataFrame(runtime["comparison"], index=["Önce", "Sonra"])
            st.table(comparison[["version", "timestamp", "n_samples", "r2_spatial_cv", "rmse_tl_m2"]])
            if st.button("Varsayılan Modele (v1.0) Sıfırla"):
                for key in ("valuation_runtime", "last_scenario_df", "last_scenario_summary", "last_scenario_pt"):
                    st.session_state.pop(key, None)
                st.rerun()
        st.markdown("#### Model Sürüm Geçmişi")
        st.dataframe(pd.DataFrame(registry["history"]), width="stretch")

    # =========================================================================
    # SEKME 5: Sonuçları İndirme & Model Açıklaması (SHAP)
    # =========================================================================
    with tab5:
        st.subheader("Değerleme Sonuçlarını İndir ve Model Şeffaflığını İncele")
        d1, d2 = st.columns(2)
        d1.download_button(
            "Tüm Parsel Değerleme Sonuçlarını İndir (CSV)",
            df[["ilan_no", "imar_durumu", "m2", "fiyat_tl", "latitude", "longitude",
                "unit_tl_m2", "predicted_tl_m2", "price_index", "fair_label"]].to_csv(index=False).encode("utf-8-sig"),
            "degerleme_sonuclari.csv",
            "text/csv",
        )
        geojson_str = json.dumps({
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [float(r["longitude"]), float(r["latitude"])]},
                    "properties": {
                        "ilan_no": str(r["ilan_no"]),
                        "imar_durumu": str(r["imar_durumu"]),
                        "m2": float(r["m2"]),
                        "unit_tl_m2": float(r["unit_tl_m2"]),
                        "predicted_tl_m2": float(r["predicted_tl_m2"]),
                        "price_index": float(r["price_index"]),
                        "fair_label": str(r["fair_label"]),
                    },
                }
                for _, r in df.iterrows()
            ],
        }, ensure_ascii=False, indent=2)
        d2.download_button(
            "Tüm Parsel Değerleme Sonuçlarını İndir (GeoJSON)",
            geojson_str.encode("utf-8"),
            "degerleme_sonuclari.geojson",
            "application/geo+json",
        )

        comp_path = PROJECT_ROOT / "models" / "model_comparison.csv"
        if comp_path.exists():
            st.markdown("#### Makine Öğrenmesi Modelleri Karşılaştırma Tablosu (Mekânsal Blok CV)")
            st.dataframe(pd.read_csv(comp_path), width="stretch")

        shap_bee = PROJECT_ROOT / "outputs" / "figures" / "shap_beeswarm.png"
        shap_bar = PROJECT_ROOT / "outputs" / "figures" / "shap_importance_bar.png"
        if shap_bee.exists() or shap_bar.exists():
            st.markdown("#### En İyi Modelin SHAP Açıklaması")
            sc1, sc2 = st.columns(2)
            if shap_bee.exists():
                sc1.image(str(shap_bee), caption="SHAP Öznitelik Etki Dağılımı (Beeswarm)")
            if shap_bar.exists():
                sc2.image(str(shap_bar), caption="SHAP Ortalama Mutlak Önem Sırası")

    render_footer_note(cfg)


if __name__ == "__main__":
    main()
