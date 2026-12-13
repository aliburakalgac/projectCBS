"""
Her sayfada zorunlu proje başlığı, tüm grup üyelerinin adları,
Danışman adı ve resmî ekspertiz olmadığına dair yasal uyarı bileşeni.
(BSM419 / CME434 Yönerge Sayfa 4–5 Zorunlu Kuralı)
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Any, Tuple

import streamlit as st
import yaml


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


@st.cache_data
def load_project_config() -> Dict[str, Any]:
    cfg_path = get_project_root() / "config" / "project_config.yaml"
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def render_branding_and_controls() -> Tuple[Dict[str, Any], bool]:
    """
    Uygulamanın her sayfasında görünür olan üst başlık, ekip/danışman künyesi,
    yasal uyarı ve çevrimiçi/çevrimdışı altlık harita anahtarını çizer.
    Döndürür: (config_dict, use_online_basemap)
    """
    cfg = load_project_config()
    proj = cfg["project"]
    members = cfg.get("team_members", [])
    member_names = ", ".join(m["name"] for m in members) if members else "Belirtilmedi"

    # Sabit Üst Başlık ve Künye Şeridi (Her sekmede/sayfada görünür)
    st.markdown(
        f"""
        <div style="background:linear-gradient(90deg,#1B5E20,#2E7D32);padding:14px 20px;border-radius:10px;color:white;margin-bottom:12px;">
            <h2 style="margin:0;color:white;font-size:1.35rem;">{proj['title']}</h2>
            <p style="margin:4px 0 0 0;font-size:0.9rem;opacity:0.95;">
                <b>{proj['course_code_primary']} / {proj['course_code_secondary']} {proj['course_name']}</b> — {proj['department']}, {proj['university']}<br/>
                <b>Grup Üyeleri:</b> {member_names} &nbsp;|&nbsp; <b>{proj['advisor']}</b>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.info(f"⚠️ {proj['disclaimer']}")

    # Sol Kenar Çubuğu (Sidebar): Künye + Altlık Harita Anahtarı (Bağımsız Arka Uç)
    with st.sidebar:
        st.markdown(f"### {proj['course_code_primary']} / {proj['course_code_secondary']} Web CBS")
        st.markdown(f"**Çalışma Alanı:** {cfg['study_area']['district']} / {cfg['study_area']['province']}")
        st.markdown(f"**{proj['advisor']}**")
        st.markdown("**Proje Ekibi:**")
        for m in members:
            st.markdown(f"- {m['name']} (`{m['student_id']}`)")

        st.divider()
        st.markdown("### Harita Katmanı Ayarı")
        use_online_basemap = st.toggle(
            "Çevrimiçi Altlık Harita (İsteğe Bağlı)",
            value=False,
            help=(
                "Kapatıldığında sistem hiçbir harici harita sunucusuna bağlanmadan "
                "yalnızca arka uçtaki yerel ilçe sınırı, mahalleler, yollar ve tahmin katmanlarıyla çalışır."
            ),
        )
        if not use_online_basemap:
            st.success("Çevrimdışı Mod Aktif: Yalnızca yerel CBS katmanları kullanılıyor.")

        st.divider()
        st.caption(proj["disclaimer"])

    return cfg, use_online_basemap
