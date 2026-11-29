"""
Google Color Palette & DealDeck-inspired Bento UI Styling for PT. MIF Logistics Dashboard.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# Official Google Color Palette (#455)
GOOGLE_BLUE = "#4285F4"
GOOGLE_GREEN = "#34A853"
GOOGLE_YELLOW = "#FBBC05"
GOOGLE_RED = "#EA4335"

SURFACE_BG = "#F4F6FA"
CARD_BG = "#FFFFFF"
TEXT_DARK = "#111827"
TEXT_MUTED = "#6B7280"
BORDER_SUBTLE = "#E5E7EB"


def inject_bento_css() -> None:
    """Inject modern Bento-grid SaaS CSS inspired by DealDeck UI & Google Palette."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            background-color: {SURFACE_BG};
            color: {TEXT_DARK};
        }}

        .stApp {{
            background-color: {SURFACE_BG};
        }}

        /* Main container padding (clears Streamlit top bar so banner corners are never clipped) */
        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}
        .block-container {{
            padding-top: 3.1rem !important;
            padding-bottom: 2rem;
            max-width: 1400px;
        }}

        /* Sidebar styling */
        section[data-testid="stSidebar"] {{
            background-color: {CARD_BG};
            border-right: 1px solid {BORDER_SUBTLE};
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {{
            height: 2.25rem !important;
            min-height: 2.25rem !important;
            padding: 0.35rem 0.9rem 0 0.9rem !important;
            margin-bottom: -2.25rem !important;
            position: relative !important;
            top: 1.1rem !important;
            z-index: 20 !important;
            pointer-events: none !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button {{
            pointer-events: auto !important;
            background-color: #E8F0FE !important;
            color: {GOOGLE_BLUE} !important;
            border: 1px solid rgba(66, 133, 244, 0.25) !important;
            border-radius: 10px !important;
            transition: background-color 0.15s ease !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button:hover {{
            background-color: #D2E3FC !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button svg {{
            color: {GOOGLE_BLUE} !important;
            fill: {GOOGLE_BLUE} !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
            padding-top: 1.1rem !important;
        }}

        /* Sidebar Nav Links (st.page_link pill style matching Google Blue theme) */
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {{
            border-radius: 999px !important;
            padding: 0.48rem 0.9rem !important;
            margin-bottom: 0.1rem !important;
        }}
        section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {{
            background-color: #F3F4F6 !important;
        }}

        /* Modern Sidebar Filter Panel Styling */
        .filter-section-header {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            margin-top: -0.75rem;
            margin-bottom: 0.75rem;
        }}
        .filter-section-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: {GOOGLE_BLUE};
            box-shadow: 0 0 0 3px rgba(66, 133, 244, 0.18);
        }}
        .filter-section-title {{
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: {TEXT_MUTED};
        }}
        section[data-testid="stSidebar"] label p {{
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            color: {TEXT_DARK} !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="input"],
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background-color: {SURFACE_BG} !important;
            border: 1px solid {BORDER_SUBTLE} !important;
            border-radius: 11px !important;
            font-size: 0.84rem !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div:focus-within,
        section[data-testid="stSidebar"] div[data-baseweb="input"]:focus-within {{
            border-color: {GOOGLE_BLUE} !important;
            box-shadow: 0 0 0 2px rgba(66, 133, 244, 0.15) !important;
        }}
        .filter-count-pill {{
            background: #E8F0FE;
            color: #1E54C7;
            border-radius: 10px;
            padding: 0.42rem 0.75rem;
            font-size: 0.78rem;
            text-align: center;
            margin-top: 0.15rem;
        }}
        section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {{
            background-color: #FFFFFF !important;
            color: {GOOGLE_BLUE} !important;
            border: 1px solid rgba(66, 133, 244, 0.35) !important;
            border-radius: 11px !important;
            font-weight: 600 !important;
            font-size: 0.84rem !important;
            transition: all 0.15s ease !important;
        }}
        section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {{
            background-color: #E8F0FE !important;
            border-color: {GOOGLE_BLUE} !important;
        }}
        .sidebar-dwh-card {{
            margin-top: 0.5rem;
            background: {SURFACE_BG};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 0.65rem 0.8rem;
        }}
        .sidebar-dwh-status {{
            display: flex;
            align-items: center;
            gap: 0.45rem;
            font-size: 0.78rem;
            font-weight: 600;
            color: {TEXT_DARK};
        }}
        .sidebar-dwh-time {{
            font-size: 0.72rem;
            color: {TEXT_MUTED};
            margin-top: 0.2rem;
        }}

        /* Hero Banner Header (Octavia Translucent Glass Overlay + 3D Thematic Artwork) */
        .hero-banner {{
            position: relative;
            overflow: hidden;
            display: flex;
            align-items: center;
            border-radius: 22px;
            padding: 2.25rem 2.6rem;
            min-height: 196px;
            margin-top: 0.25rem;
            margin-bottom: 1.5rem;
            color: #FFFFFF;
            background-size: cover;
            background-position: right center;
            background-repeat: no-repeat;
            box-shadow: 0 14px 32px rgba(66, 133, 244, 0.22);
        }}
        .hero-banner-content {{
            position: relative;
            z-index: 2;
            max-width: 60%;
        }}
        .hero-banner-pill {{
            display: inline-block;
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            background: rgba(255, 255, 255, 0.22);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.30);
            color: #FFFFFF;
            padding: 0.32rem 0.9rem;
            border-radius: 999px;
            margin-bottom: 0.75rem;
        }}
        .hero-banner-title {{
            font-size: 2.1rem;
            font-weight: 700;
            color: #FFFFFF;
            margin: 0;
            line-height: 1.18;
            letter-spacing: -0.02em;
            text-shadow: 0 2px 10px rgba(17, 24, 39, 0.16);
        }}
        .hero-banner-sub {{
            font-size: 0.96rem;
            color: rgba(255, 255, 255, 0.93);
            margin-top: 0.5rem;
            line-height: 1.48;
            text-shadow: 0 1px 6px rgba(17, 24, 39, 0.14);
        }}
        .user-pill {{
            display: flex;
            flex-direction: column;
            align-items: flex-start;
            width: 100%;
            background: transparent;
            border: none;
            padding: 0.1rem 0 0 0;
            margin-bottom: 0.1rem;
            box-sizing: border-box;
        }}
        .user-avatar {{
            width: 32px;
            height: 32px;
            border-radius: 50%;
            background: linear-gradient(135deg, {GOOGLE_BLUE}, #2563EB);
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 0.85rem;
        }}
        .user-meta-name {{
            font-size: 0.85rem;
            font-weight: 600;
            color: {TEXT_DARK};
            line-height: 1.1;
        }}
        .user-meta-role {{
            font-size: 0.72rem;
            color: {TEXT_MUTED};
        }}

        /* Bento KPI Cards */
        .kpi-card {{
            background-color: {CARD_BG};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 18px;
            padding: 1.15rem 1.25rem;
            box-shadow: 0 4px 14px rgba(17, 24, 39, 0.03);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
            height: 164px;
            min-height: 164px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-sizing: border-box;
        }}
        .kpi-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 8px 20px rgba(17, 24, 39, 0.06);
        }}
        .kpi-card-featured {{
            background: linear-gradient(135deg, {GOOGLE_BLUE} 0%, #2B6CE8 100%);
            border: none;
            color: #FFFFFF;
            box-shadow: 0 10px 24px rgba(66, 133, 244, 0.28);
        }}

        .kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.85rem;
        }}
        .kpi-icon-box {{
            width: 46px;
            height: 46px;
            border-radius: 13px;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 5px;
            font-size: 1.15rem;
            background-color: #F4F6FA;
            border: 1px solid rgba(229, 231, 235, 0.7);
            color: {TEXT_DARK};
            box-sizing: border-box;
        }}
        .kpi-card-featured .kpi-icon-box {{
            background-color: rgba(255, 255, 255, 0.22);
            backdrop-filter: blur(6px);
            border: 1px solid rgba(255, 255, 255, 0.28);
            color: #FFFFFF;
        }}
        .kpi-icon-box img {{
            width: 100%;
            height: 100%;
            object-fit: contain;
            filter: drop-shadow(0 2px 4px rgba(17, 24, 39, 0.12));
        }}

        .kpi-badge {{
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.22rem 0.6rem;
            border-radius: 999px;
        }}
        .badge-green {{ background-color: #E6F4EA; color: {GOOGLE_GREEN}; }}
        .badge-yellow {{ background-color: #FEF7E0; color: #B06000; }}
        .badge-red {{ background-color: #FCE8E6; color: {GOOGLE_RED}; }}
        .badge-blue {{ background-color: #E8F0FE; color: {GOOGLE_BLUE}; }}
        .badge-glass {{ background-color: rgba(255, 255, 255, 0.22); color: #FFFFFF; }}

        .kpi-label {{
            font-size: 0.85rem;
            font-weight: 500;
            color: {TEXT_MUTED};
            margin-bottom: 0.25rem;
        }}
        .kpi-card-featured .kpi-label {{
            color: rgba(255, 255, 255, 0.88);
        }}

        .kpi-value-row {{
            display: flex;
            align-items: baseline;
            gap: 0.55rem;
            flex-wrap: nowrap;
        }}
        .kpi-value {{
            font-size: 1.75rem;
            font-weight: 700;
            color: {TEXT_DARK};
            line-height: 1.15;
            letter-spacing: -0.02em;
            white-space: nowrap;
        }}
        .kpi-card-featured .kpi-value {{
            color: #FFFFFF;
        }}
        .kpi-subtext {{
            font-size: 0.74rem;
            color: {TEXT_MUTED};
            line-height: 1.25;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .kpi-card-featured .kpi-subtext {{
            color: rgba(255, 255, 255, 0.82);
        }}

        /* Chart Card Container */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {CARD_BG};
            border-radius: 18px !important;
            border: 1px solid {BORDER_SUBTLE} !important;
            padding: 1rem 1.15rem !important;
            box-shadow: 0 4px 14px rgba(17, 24, 39, 0.03);
        }}

        .card-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {TEXT_DARK};
            margin: 0;
        }}
        .card-subtitle {{
            font-size: 0.8rem;
            color: {TEXT_MUTED};
            margin-bottom: 0.5rem;
        }}

        /* Hide default Streamlit footer, deploy button & menu clutter while keeping sidebar toggle */
        #MainMenu {{visibility: hidden;}}
        footer {{visibility: hidden;}}
        .stAppDeployButton, div[data-testid="stDeployButton"] {{display: none !important;}}

        /* Replace default Streamlit running/rowing status icon with modern Google Blue spinner */
        @keyframes mifSpin {{
            from {{ transform: rotate(0deg); }}
            to {{ transform: rotate(360deg); }}
        }}
        div[data-testid="stStatusWidget"] img,
        div[data-testid="stStatusWidget"] svg {{
            display: none !important;
        }}
        div[data-testid="stStatusWidget"] {{
            display: flex !important;
            align-items: center !important;
            gap: 0.45rem !important;
        }}
        div[data-testid="stStatusWidget"]::before {{
            content: "";
            display: inline-block;
            width: 20px;
            height: 20px;
            border: 3px solid #D2E3FC;
            border-top-color: {GOOGLE_BLUE};
            border-radius: 50%;
            animation: mifSpin 0.7s linear infinite;
            flex-shrink: 0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


@lru_cache(maxsize=8)
def _get_banner_data_uri(variant: str) -> str:
    """Load and base64-encode the thematic banner (JPG or SVG) for the module."""
    jpg_path = ASSETS_DIR / f"banner_{variant}.jpg"
    if jpg_path.exists():
        b64 = base64.b64encode(jpg_path.read_bytes()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"
    svg_path = ASSETS_DIR / f"banner_{variant}.svg"
    if svg_path.exists():
        b64 = base64.b64encode(svg_path.read_bytes()).decode("ascii")
        return f"data:image/svg+xml;base64,{b64}"
    return ""


def render_page_header(
    title: str,
    subtitle: str,
    pill_text: str = "PT. MIF Logistics",
    variant: str = "overview",
) -> None:
    """Render Octavia-style translucent Google Blue glass hero banner with 3D thematic backdrop."""
    data_uri = _get_banner_data_uri(variant)
    if data_uri:
        bg_style = (
            "background-image: "
            "linear-gradient(95deg, rgba(30, 84, 199, 0.88) 0%, rgba(66, 133, 244, 0.74) 44%, "
            "rgba(66, 133, 244, 0.24) 76%, rgba(66, 133, 244, 0.10) 100%), "
            f"url('{data_uri}');"
        )
    else:
        bg_style = f"background: linear-gradient(135deg, {GOOGLE_BLUE} 0%, #1E54C7 100%);"

    st.markdown(
        f"""
        <div class="hero-banner" style="{bg_style}">
            <div class="hero-banner-content">
                <span class="hero-banner-pill">{pill_text}</span>
                <div class="hero-banner-title">{title}</div>
                <div class="hero-banner-sub">{subtitle}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@lru_cache(maxsize=32)
def _get_kpi_icon_data_uri(icon_key: str) -> str:
    """Load and base64-encode a 3D matte clay KPI icon (PNG or SVG)."""
    png_path = ASSETS_DIR / f"{icon_key}.png"
    if png_path.exists():
        b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    svg_path = ASSETS_DIR / f"{icon_key}.svg"
    if svg_path.exists():
        b64 = base64.b64encode(svg_path.read_bytes()).decode("ascii")
        return f"data:image/svg+xml;base64,{b64}"
    return ""


def render_kpi_card(
    label: str,
    value: str,
    badge_text: str,
    badge_tone: str = "green",
    subtext: str = "",
    icon: str = "kpi_shipments",
    featured: bool = False,
) -> None:
    """Render a DealDeck-style rounded Bento KPI Card with 3D clay icon."""
    card_cls = "kpi-card kpi-card-featured" if featured else "kpi-card"
    badge_cls = "badge-glass" if featured else f"badge-{badge_tone}"
    icon_uri = _get_kpi_icon_data_uri(icon)
    icon_html = (
        f'<img src="{icon_uri}" alt="{label}" />'
        if icon_uri
        else icon
    )
    st.markdown(
        f"""
        <div class="{card_cls}">
            <div class="kpi-top">
                <div class="kpi-icon-box">{icon_html}</div>
                <span class="kpi-badge {badge_cls}">{badge_text}</span>
            </div>
            <div>
                <div class="kpi-label">{label}</div>
                <div class="kpi-value-row">
                    <span class="kpi-value">{value}</span>
                    <span class="kpi-subtext">{subtext}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig, height: int = 320):
    """Apply clean Google-themed styling and dark sleek tooltips to Plotly figures."""
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=18, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, Segoe UI, sans-serif", color=TEXT_DARK, size=12),
        hoverlabel=dict(
            bgcolor="#111827",
            font_color="#FFFFFF",
            font_size=12,
            bordercolor="#111827",
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
        ),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=BORDER_SUBTLE)
    fig.update_yaxes(gridcolor="#F1F5F9", zeroline=False, showline=False)
    return fig
