"""
Module 1: Executive Logistics Overview (Ringkasan Eksekutif)
Follows DealDeck Bento Grid + Google Color Palette (#4285F4, #34A853, #FBBC05, #EA4335).
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data_loader import render_filter_status_banner
from utils.theme import (
    GOOGLE_BLUE,
    GOOGLE_GREEN,
    GOOGLE_RED,
    GOOGLE_YELLOW,
    apply_plotly_theme,
    render_kpi_card,
    render_page_header,
)


def render_overview(df: pd.DataFrame) -> None:
    render_page_header(
        title="Ringkasan Eksekutif Logistik",
        subtitle="Pemantauan performa pengiriman kargo koridor Trans Jawa PT. MIF Logistics secara menyeluruh.",
        pill_text="Modul 1 • Ringkasan Eksekutif",
        variant="overview",
    )

    render_filter_status_banner(df, page_key="overview")

    if df.empty:
        st.warning("Tidak ada data yang cocok dengan kombinasi filter saat ini. Klik 'Hapus Filter' atau 'Atur Ulang Filter' pada panel samping.")
        return

    # Compute KPIs
    total_shipments = len(df)
    active_corridors = int(df["Corridor_Code"].nunique())
    otdr = (1.0 - df["Is_Delayed_Flag"].mean()) * 100.0
    delayed_df = df[df["Is_Delayed_Flag"] == 1]
    avg_delay_min = delayed_df["Delay_Duration_Minutes"].mean() if not delayed_df.empty else 0.0
    avg_delay_hrs = avg_delay_min / 60.0
    fleet_avail = (1.0 - df["Is_Mechanical_Issue_Flag"].mean()) * 100.0

    # DealDeck-style Asymmetric Hero Bento: 2x2 KPI Cards on Left + Traffic Ring Summary on Right
    left_col, right_col = st.columns([1.45, 1.0], gap="medium")

    with left_col:
        r1_c1, r1_c2 = st.columns(2, gap="medium")
        with r1_c1:
            otdr_delta = otdr - 85.0
            sign = "+" if otdr_delta >= 0 else ""
            render_kpi_card(
                label="Tingkat Ketepatan Pengiriman",
                value=f"{otdr:.1f}%",
                badge_text=f"{sign}{otdr_delta:.1f}% dari target",
                badge_tone="green" if otdr >= 85.0 else "red",
                subtext="Target minimal 85%",
                icon="kpi_otdr",
                featured=True,
            )
        with r1_c2:
            render_kpi_card(
                label="Total Pengiriman",
                value=f"{total_shipments:,}",
                badge_text=f"{active_corridors} Koridor",
                badge_tone="blue",
                subtext="Perjalanan tercatat",
                icon="kpi_shipments",
            )

        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

        r2_c1, r2_c2 = st.columns(2, gap="medium")
        with r2_c1:
            render_kpi_card(
                label="Rata Rata Keterlambatan",
                value=f"{avg_delay_hrs:.2f} Jam",
                badge_text=f"{avg_delay_min:.0f} Menit",
                badge_tone="red" if avg_delay_min > 60 else "yellow",
                subtext="Trip berstatus terlambat",
                icon="kpi_delay",
            )
        with r2_c2:
            render_kpi_card(
                label="Indeks Kesiapan Armada",
                value=f"{fleet_avail:.1f}%",
                badge_text=f"{int(df['Is_Mechanical_Issue_Flag'].sum())} Rusak Mesin",
                badge_tone="green" if fleet_avail >= 80.0 else "yellow",
                subtext="Armada bebas mogok",
                icon="kpi_availability",
            )

    with right_col:
        with st.container(border=True, height=360):
            st.markdown('<div class="card-title">Distribusi Kondisi Lalu Lintas</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Proporsi kondisi jalur operasional Trans Jawa</div>', unsafe_allow_html=True)

            traffic_label_map = {
                "Clear": "Lancar",
                "Heavy": "Padat",
                "Detour": "Dialihkan",
            }
            traffic_counts = df["Traffic_Status"].map(traffic_label_map).fillna(df["Traffic_Status"]).value_counts().reset_index()
            traffic_counts.columns = ["Kondisi", "Trips"]
            color_map = {
                "Lancar": GOOGLE_GREEN,
                "Padat": GOOGLE_YELLOW,
                "Dialihkan": GOOGLE_RED,
            }
            fig_donut = px.pie(
                traffic_counts,
                names="Kondisi",
                values="Trips",
                hole=0.64,
                color="Kondisi",
                color_discrete_map=color_map,
            )
            fig_donut.update_traces(
                textposition="inside",
                textinfo="percent",
                hovertemplate="<b>%{label}</b><br>Perjalanan: %{value}<br>Porsi: %{percent}<extra></extra>",
            )
            apply_plotly_theme(fig_donut, height=246)
            fig_donut.update_layout(
                margin=dict(l=8, r=8, t=12, b=38),
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.06,
                    xanchor="center",
                    x=0.5,
                    bgcolor="rgba(0,0,0,0)",
                    font=dict(size=11.5),
                ),
            )
            st.plotly_chart(fig_donut, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # Bottom Chart Row: Monthly OTDR Trend + Corridor Ranking
    c_trend, c_rank = st.columns([1.3, 1.0], gap="medium")

    with c_trend:
        with st.container(border=True):
            st.markdown('<div class="card-title">Tren Bulanan Ketepatan Waktu Pengiriman</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Perbandingan pencapaian bulanan terhadap garis target SLA 85%</div>', unsafe_allow_html=True)

            monthly = (
                df.groupby(["Year", "Month_Number", "Month_Name"], as_index=False)
                .agg(
                    Total=("Delivery_Count", "sum"),
                    Delayed=("Is_Delayed_Flag", "sum"),
                )
                .sort_values(["Year", "Month_Number"])
            )
            bulan_id = {
                1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun",
                7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des",
            }
            monthly["OTDR_Pct"] = ((1 - monthly["Delayed"] / monthly["Total"]) * 100).round(1)
            monthly["Periode"] = (
                monthly["Month_Number"].map(bulan_id).fillna(monthly["Month_Name"].str[:3])
                + " "
                + monthly["Year"].astype(str)
            )

            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Scatter(
                    x=monthly["Periode"],
                    y=monthly["OTDR_Pct"],
                    mode="lines+markers",
                    name="Ketepatan Aktual (%)",
                    line=dict(color=GOOGLE_BLUE, width=3, shape="spline"),
                    marker=dict(size=8, color=GOOGLE_BLUE, line=dict(color="#FFFFFF", width=2)),
                    fill="tozeroy",
                    fillcolor="rgba(66, 133, 244, 0.10)",
                    hovertemplate="<b>%{x}</b><br>Ketepatan: %{y:.1f}%<extra></extra>",
                )
            )
            fig_trend.add_hline(
                y=85.0,
                line_dash="dash",
                line_color=GOOGLE_GREEN,
                annotation_text="Target SLA (85%)",
                annotation_position="top right",
            )
            apply_plotly_theme(fig_trend, height=300)
            fig_trend.update_xaxes(automargin=True)
            fig_trend.update_yaxes(range=[0, 108], title_text="Ketepatan (%)", automargin=True)
            st.plotly_chart(fig_trend, use_container_width=True)

    with c_rank:
        with st.container(border=True):
            st.markdown('<div class="card-title">Peringkat Ketepatan per Koridor Rute</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Identifikasi koridor berkinerja terbaik dan paling rentan</div>', unsafe_allow_html=True)

            corr = (
                df.groupby("Corridor_Code", as_index=False)
                .agg(Total=("Delivery_Count", "sum"), Delayed=("Is_Delayed_Flag", "sum"))
            )
            corr["OTDR_Pct"] = ((1 - corr["Delayed"] / corr["Total"]) * 100).round(1)
            corr = corr.sort_values("OTDR_Pct", ascending=True)
            corr["Color"] = corr["OTDR_Pct"].apply(
                lambda x: GOOGLE_GREEN if x >= 60 else (GOOGLE_YELLOW if x >= 45 else GOOGLE_RED)
            )

            fig_corr = go.Figure(
                go.Bar(
                    x=corr["OTDR_Pct"],
                    y=corr["Corridor_Code"],
                    orientation="h",
                    marker=dict(color=corr["Color"], cornerradius=8),
                    text=corr["OTDR_Pct"].apply(lambda x: f"{x:.1f}%"),
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b><br>Ketepatan: %{x:.1f}%<extra></extra>",
                )
            )
            apply_plotly_theme(fig_corr, height=300)
            fig_corr.update_xaxes(range=[0, 114], title_text="Ketepatan (%)")
            fig_corr.update_yaxes(automargin=True)
            st.plotly_chart(fig_corr, use_container_width=True)

    with st.expander("Panduan Definisi Indikator Kinerja dan Cara Membaca Visualisasi"):
        st.markdown(
            "**1. Rincian Empat Kartu Ringkasan KPI (Bento Grid):**\n"
            "- **Tingkat Ketepatan Pengiriman (OTDR):** Persentase pengiriman yang tiba sebelum atau tepat pada estimasi waktu tiba (ETA). Lencana di kanan atas menunjukkan selisih pencapaian terhadap target minimal SLA 85% (*rincian penyebab keterlambatan per koridor tersedia pada Modul Pengiriman dan Rute*).\n"
            "- **Total Pengiriman:** Total volume perjalanan pengiriman kargo yang tercatat pada 10 koridor operasional sesuai rentang filter aktif (*riwayat detail per perjalanan tersedia pada Modul Armada dan Risiko*).\n"
            "- **Rata Rata Keterlambatan:** Rata rata durasi keterlambatan khusus untuk pengiriman berstatus terlambat, ditampilkan dalam satuan jam beserta konversi menit pada lencana merah (*perbandingan durasi rencana vs aktual tiap koridor tersedia pada Modul Pengiriman dan Rute*).\n"
            "- **Indeks Kesiapan Armada:** Persentase perjalanan yang terselesaikan tanpa kendala mogok mekanis. Lencana **Rusak Mesin** menampilkan jumlah perjalanan yang mengalami gangguan mekanis (*rincian per unit truk dan tingkat beban muatan tersedia pada Modul Armada dan Risiko*).\n\n"
            "**2. Penjelasan Grafik pada Modul Ini:**\n"
            "- **Distribusi Kondisi Lalu Lintas (Grafik Donat):** Menampilkan porsi perjalanan dalam kondisi jalur *Lancar*, *Padat*, dan *Dialihkan* (*Detour*).\n"
            "- **Tren Bulanan Ketepatan Waktu (Grafik Garis):** Memantau fluktuasi pencapaian ketepatan waktu setiap bulan dibandingkan garis putus hijau target SLA 85%.\n"
            "- **Peringkat Ketepatan per Koridor Rute (Grafik Batang Horizontal):** Mengurutkan koridor rute untuk menyoroti jalur berkinerja terbaik hingga koridor yang paling sering terlambat."
        )
