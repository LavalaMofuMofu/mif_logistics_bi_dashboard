"""
Main Entry Point for PT. MIF Logistics BI Dashboard.
Streamlit Multi-Page App + Plotly Visualizations + Google Palette + DealDeck Bento UI.
Run with: python -m streamlit run dashboard/app.py
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path

import streamlit as st

# Ensure dashboard root is importable
DASHBOARD_DIR = Path(__file__).resolve().parent
if str(DASHBOARD_DIR) not in sys.path:
    sys.path.insert(0, str(DASHBOARD_DIR))

from utils.data_loader import get_joined_analytical_view, render_global_sidebar_filters
from utils.theme import inject_bento_css
from views.data_quality import render_data_quality
from views.fleet_risk import render_fleet_risk
from views.hub_dwell import render_hub_dwell
from views.overview import render_overview
from views.route_performance import render_route_performance


st.set_page_config(
    page_title="PT. MIF Logistics | Dasbor Analitik",
    page_icon=str(DASHBOARD_DIR / "assets" / "favicon.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_bento_css()

# Load Gold Star Schema
df_all = get_joined_analytical_view()

# Define pages & hide default top nav so we control exact sidebar vertical order
p_overview = st.Page(
    lambda: render_overview(st.session_state["df_filtered"]),
    title="Ringkasan Eksekutif",
    icon=":material/dashboard:",
    url_path="overview",
    default=True,
)
p_route = st.Page(
    lambda: render_route_performance(st.session_state["df_filtered"]),
    title="Pengiriman dan Rute",
    icon=":material/route:",
    url_path="route-performance",
)
p_hub = st.Page(
    lambda: render_hub_dwell(st.session_state["df_filtered"]),
    title="Antrean Gudang Hub",
    icon=":material/warehouse:",
    url_path="hub-dwell",
)
p_fleet = st.Page(
    lambda: render_fleet_risk(st.session_state["df_filtered"]),
    title="Armada dan Risiko",
    icon=":material/local_shipping:",
    url_path="fleet-risk",
)
p_quality = st.Page(
    lambda: render_data_quality(df_all),
    title="Kualitas Data",
    icon=":material/verified:",
    url_path="data-quality",
)

pg = st.navigation([p_overview, p_route, p_hub, p_fleet, p_quality], position="hidden")

# Sidebar top-to-bottom order: Branding -> Navigation Links -> Filters
logo_path = DASHBOARD_DIR / "assets" / "logo_truck.png"
logo_b64 = base64.b64encode(logo_path.read_bytes()).decode("ascii") if logo_path.exists() else ""

with st.sidebar:
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:0.65rem; padding: 0 2.6rem 0.55rem 0;">
            <div style="width:40px; height:40px; border-radius:10px; background:#E8F0FE;
                        border: 1px solid rgba(66, 133, 244, 0.25);
                        display:flex; align-items:center; justify-content:center;
                        padding: 4px; flex-shrink:0;">
                <img src="data:image/png;base64,{logo_b64}" style="width:100%; height:100%; object-fit:contain;" />
            </div>
            <div>
                <div style="font-weight:700; font-size:1.05rem; color:#111827; line-height:1.15;">MIF Logistics</div>
                <div style="font-size:0.74rem; color:#6B7280;">Portal Analitik Armada</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div style="height: 8px;"></div>', unsafe_allow_html=True)

    st.markdown(
        """
        <span class="nav-style-hook"></span>
        <style>
        div[data-testid="stElementContainer"]:has(.nav-style-hook),
        div[data-testid="stElementContainer"]:has(.nav-active-marker) {
            display: none !important;
        }
        div[data-testid="stElementContainer"]:has(.nav-active-marker) + div[data-testid="stElementContainer"] a[data-testid="stPageLink-NavLink"],
        div[data-testid="stElementContainer"]:has(.nav-active-marker) + div[data-testid="stElementContainer"] a {
            background-color: #4285F4 !important;
            color: #FFFFFF !important;
            border-radius: 999px !important;
            font-weight: 600 !important;
            box-shadow: 0 4px 12px rgba(66, 133, 244, 0.28) !important;
        }
        div[data-testid="stElementContainer"]:has(.nav-active-marker) + div[data-testid="stElementContainer"] a[data-testid="stPageLink-NavLink"] *,
        div[data-testid="stElementContainer"]:has(.nav-active-marker) + div[data-testid="stElementContainer"] a * {
            color: #FFFFFF !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    for page_obj in (p_overview, p_route, p_hub, p_fleet, p_quality):
        if pg == page_obj or pg.url_path == page_obj.url_path:
            st.markdown('<span class="nav-active-marker"></span>', unsafe_allow_html=True)
        st.page_link(page_obj, width="stretch")
    st.divider()

df_filtered = render_global_sidebar_filters(df_all)
st.session_state["df_filtered"] = df_filtered

pg.run()
