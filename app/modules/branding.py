"""
Her sayfada zorunlu proje başlığı, tüm grup üyelerinin adları,
Danışman adı ve isteğe bağlı altlık harita kontrolü bileşeni.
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
    Kenar çubuğu olmadan her görünümde proje başlığını, ekip ve danışman
    künyesini ve isteğe bağlı çevrimiçi altlık harita anahtarını çizer.
    Döndürür: (config_dict, use_online_basemap)
    """
    cfg = load_project_config()
    proj = cfg["project"]
    members = cfg.get("team_members", [])
    member_names = ", ".join(m["name"] for m in members) if members else "Belirtilmedi"

    st.markdown(
        f"""
        <style>
            section[data-testid="stSidebar"],
            div[data-testid="collapsedControl"] {{
                display: none !important;
            }}
        </style>
        <div style="background:linear-gradient(90deg,#1B5E20,#2E7D32);padding:14px 20px;border-radius:10px;color:white;margin-bottom:10px;">
            <h2 style="margin:0;color:white;font-size:1.35rem;">{proj['title']}</h2>
            <p style="margin:4px 0 0 0;font-size:0.9rem;opacity:0.95;">
                <b>{proj['course_code_primary']} / {proj['course_code_secondary']} {proj['course_name']}</b> — {proj['department']}, {proj['university']}<br/>
                <b>Grup Üyeleri:</b> {member_names} &nbsp;|&nbsp; <b>{proj['advisor']}</b>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_area, c_base = st.columns([3, 1.4])
    with c_area:
        st.caption(f"Çalışma Alanı: {cfg['study_area']['district']} / {cfg['study_area']['province']} ({cfg['study_area']['crs_projected']})")
    with c_base:
        use_online_basemap = st.toggle(
            "Çevrimiçi Altlık Harita (İsteğe Bağlı)",
            value=False,
            help="Kapalıyken sistem harici harita sunucusuna bağlanmadan yalnızca yerel CBS katmanlarıyla çalışır.",
        )

    return cfg, use_online_basemap


def render_footer_note(cfg: Dict[str, Any]) -> None:
    """Yönerge Sayfa 4 gereği sonuçların resmî ekspertiz olmadığını belirten sade alt not."""
    st.divider()
    st.caption(f"Bilgilendirme: {cfg['project']['disclaimer']}")
