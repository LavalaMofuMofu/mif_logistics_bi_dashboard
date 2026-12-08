"""
Module 3: Hub Dwell Time & Bottleneck Analysis (Analisis Antrean Gudang)
Hub Dwell Time vs 45m Threshold + Hub x Operational Shift Heatmap.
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


def render_hub_dwell(df: pd.DataFrame) -> None:
    render_page_header(
        title="Analisis Antrean Gudang Hub",
        subtitle="Identifikasi titik kemacetan antrean bongkar muat pada jaringan fasilitas hub transit dan shift operasional.",
        pill_text="Modul 3 • Antrean Gudang",
        variant="hub",
    )

    render_filter_status_banner(df, page_key="hub")

    if df.empty:
        st.warning("Tidak ada data antrean hub untuk filter terpilih. Silakan klik 'Hapus Filter' atau 'Atur Ulang Filter'.")
        return

    avg_wait = df["Waiting_Time_Minutes"].mean()
    severe_count = int(df["Is_Severe_Dwell_Flag"].sum())
    hub_stats = df.groupby("Hub_Name", as_index=False)["Waiting_Time_Minutes"].mean()
    worst_hub = hub_stats.sort_values("Waiting_Time_Minutes", ascending=False).iloc[0]
    shift_stats = df.groupby("Operational_Shift", as_index=False)["Waiting_Time_Minutes"].mean()
    peak_shift = shift_stats.sort_values("Waiting_Time_Minutes", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        render_kpi_card(
            label="Rata Rata Waktu Tunggu Hub",
            value=f"{avg_wait:.1f} Menit",
            badge_text="Batas <= 45 Menit",
            badge_tone="green" if avg_wait <= 45 else "red",
            icon="kpi_hub_wait",
            featured=True,
        )
    with c2:
        render_kpi_card(
            label="Antrean Kritis (> 45 Menit)",
            value=f"{severe_count:,}",
            badge_text=f"{(severe_count / len(df) * 100):.1f}%",
            badge_tone="red",
            icon="kpi_severe_dwell",
        )
    with c3:
        render_kpi_card(
            label="Hub Antrean Terpadat",
            value=f"{worst_hub['Hub_Name']}",
            badge_text=f"{worst_hub['Waiting_Time_Minutes']:.1f} Menit",
            badge_tone="yellow",
            icon="kpi_worst_hub",
        )
    with c4:
        render_kpi_card(
            label="Shift Operasional Terpadat",
            value=f"{peak_shift['Operational_Shift']}",
            badge_text=f"{peak_shift['Waiting_Time_Minutes']:.1f} Menit",
            badge_tone="blue",
            icon="kpi_peak_shift",
        )

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    hub_agg = (
        df.groupby(["Hub_Name", "City"], as_index=False)
        .agg(Avg_Wait=("Waiting_Time_Minutes", "mean"), Events=("Hub_Name", "count"))
        .sort_values("Avg_Wait", ascending=True)
    )
    hub_agg["Color"] = hub_agg["Avg_Wait"].apply(
        lambda x: GOOGLE_RED if x > 45 else (GOOGLE_YELLOW if x >= 35 else GOOGLE_GREEN)
    )
    chart_h = max(430, len(hub_agg) * 32 + 65)

    col_bar, col_heat = st.columns([1.15, 1.15], gap="medium")

    with col_bar:
        with st.container(border=True):
            st.markdown('<div class="card-title">Rata Rata Waktu Tunggu per Fasilitas Hub</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Garis putus merah menandai ambang batas toleransi antrean 45 menit</div>', unsafe_allow_html=True)

            hub_text_colors = [
                "#111827" if c == GOOGLE_YELLOW else "#FFFFFF"
                for c in hub_agg["Color"]
            ]
            fig_hub = go.Figure(
                go.Bar(
                    x=hub_agg["Avg_Wait"].round(1),
                    y=hub_agg["Hub_Name"],
                    orientation="h",
                    marker=dict(color=hub_agg["Color"], cornerradius=7),
                    text=hub_agg["Avg_Wait"].apply(lambda x: f"{x:.1f} m  "),
                    textposition="inside",
                    insidetextanchor="end",
                    textfont=dict(color=hub_text_colors, size=11.5, family="Inter, Segoe UI, sans-serif"),
                    cliponaxis=False,
                    customdata=hub_agg[["City", "Events"]].values,
                    hovertemplate=(
                        "<b>%{y}</b> (%{customdata[0]})<br>"
                        "Rata Rata Tunggu: <b>%{x:.1f} Menit</b><br>"
                        "Jumlah Antrean: %{customdata[1]:,} kejadian<extra></extra>"
                    ),
                )
            )
            fig_hub.add_vline(
                x=45.0,
                line_dash="dash",
                line_color=GOOGLE_RED,
                annotation_text="Batas 45 Menit",
                annotation_position="top",
                annotation_yshift=10,
                annotation_font=dict(size=11, color=GOOGLE_RED),
            )
            apply_plotly_theme(fig_hub, height=chart_h)
            fig_hub.update_layout(margin=dict(l=8, r=28, t=36, b=16), bargap=0.28)
            fig_hub.update_xaxes(range=[0, max(58, hub_agg["Avg_Wait"].max() + 12)], title_text="Menit")
            fig_hub.update_yaxes(automargin=True, tickfont=dict(size=11))
            st.plotly_chart(fig_hub, use_container_width=True)

    with col_heat:
        with st.container(border=True):
            st.markdown('<div class="card-title">Peta Panas Antrean: Hub vs Shift</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Pemetaan rata rata waktu tunggu (Menit) pada setiap kombinasi shift</div>', unsafe_allow_html=True)

            hub_order_desc = hub_agg.sort_values("Avg_Wait", ascending=False)["Hub_Name"].tolist()
            pivot = (
                df.pivot_table(
                    index="Hub_Name",
                    columns="Operational_Shift",
                    values="Waiting_Time_Minutes",
                    aggfunc="mean",
                )
                .reindex(hub_order_desc)
                .round(1)
            )

            fig_heat = px.imshow(
                pivot,
                text_auto=".1f",
                aspect="auto",
                color_continuous_scale=[GOOGLE_GREEN, GOOGLE_YELLOW, GOOGLE_RED],
                labels=dict(x="Shift Operasional", y="", color="Menit"),
            )
            fig_heat.update_traces(
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Shift: <b>%{x}</b><br>"
                    "Rata Rata Tunggu: <b>%{z:.1f} Menit</b><extra></extra>"
                )
            )
            apply_plotly_theme(fig_heat, height=chart_h)
            fig_heat.update_layout(
                margin=dict(l=24, r=14, t=20, b=16),
                coloraxis_colorbar=dict(title="Menit", thickness=12, len=0.85),
            )
            fig_heat.update_yaxes(automargin=True, ticklabelstandoff=4, tickfont=dict(size=11))
            fig_heat.update_xaxes(automargin=True, tickfont=dict(size=11))
            st.plotly_chart(fig_heat, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="card-title">Pola Rata Rata Waktu Tunggu per Jam (00.00 sampai 23.00 WIB)</div>', unsafe_allow_html=True)
        st.markdown('<div class="card-subtitle">Memantau jam kedatangan armada dengan lonjakan antrean tertinggi sepanjang 24 jam</div>', unsafe_allow_html=True)

        hourly = (
            df.groupby("Hour_24", as_index=False)
            .agg(Avg_Wait=("Waiting_Time_Minutes", "mean"), Events=("Hub_Name", "count"))
            .sort_values("Hour_24")
        )
        hourly["Jam"] = hourly["Hour_24"].apply(lambda h: f"{int(h):02d}:00")

        fig_hr = go.Figure()
        fig_hr.add_trace(
            go.Scatter(
                x=hourly["Jam"],
                y=hourly["Avg_Wait"].round(1),
                mode="lines+markers",
                name="Rata Waktu Tunggu",
                line=dict(color=GOOGLE_BLUE, width=2.8, shape="spline"),
                marker=dict(size=6, color=GOOGLE_BLUE, line=dict(color="#FFFFFF", width=1.5)),
                fill="tozeroy",
                fillcolor="rgba(66, 133, 244, 0.10)",
                customdata=hourly["Events"],
                hovertemplate="<b>Pukul %{x} WIB</b><br>Rata Tunggu: %{y:.1f} Menit<br>Jumlah Antrean: %{customdata}<extra></extra>",
            )
        )
        fig_hr.add_hline(
            y=45.0,
            line_dash="dash",
            line_color=GOOGLE_RED,
            annotation_text="Batas 45 Menit",
            annotation_position="top right",
        )
        apply_plotly_theme(fig_hr, height=290)
        fig_hr.update_xaxes(automargin=True)
        fig_hr.update_yaxes(range=[0, max(55, hourly["Avg_Wait"].max() + 8)], title_text="Menit", automargin=True)
        st.plotly_chart(fig_hr, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="card-title">Tabel Ringkasan Antrean per Fasilitas Hub</div>', unsafe_allow_html=True)
        st.markdown('<div class="card-subtitle">Rekapitulasi performa bongkar muat tiap gudang transit</div>', unsafe_allow_html=True)

        hub_tbl = (
            df.groupby(["Hub_Name", "City", "Province"], as_index=False)
            .agg(
                Total_Antrean=("Hub_Name", "count"),
                Kritis=("Is_Severe_Dwell_Flag", "sum"),
                Rata_Menit=("Waiting_Time_Minutes", "mean"),
                Maks_Menit=("Waiting_Time_Minutes", "max"),
            )
            .sort_values("Rata_Menit", ascending=False)
        )
        hub_tbl["Rata_Menit"] = hub_tbl["Rata_Menit"].round(1)
        hub_tbl = hub_tbl.rename(
            columns={
                "Hub_Name": "Fasilitas Hub",
                "City": "Kota",
                "Province": "Provinsi",
                "Total_Antrean": "Total Antrean",
                "Kritis": "Kritis (>45m)",
                "Rata_Menit": "Rata Tunggu (Menit)",
                "Maks_Menit": "Maks (Menit)",
            }
        )
        st.dataframe(hub_tbl, use_container_width=True, hide_index=True, height=320)
        st.download_button(
            label="Unduh Ringkasan Antrean Hub (CSV)",
            data=hub_tbl.to_csv(index=False).encode("utf-8"),
            file_name="ringkasan_antrean_hub_mif.csv",
            mime="text/csv",
        )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.expander("Panduan Definisi Indikator dan Cara Membaca Visualisasi Antrean Hub"):
        st.markdown(
            "**1. Indikator Kinerja Utama (Kartu KPI):**\n"
            "- **Rata Rata Waktu Tunggu Hub:** Durasi rata rata armada menunggu proses bongkar muat di seluruh jaringan hub transit (batas toleransi maksimal 45 menit).\n"
            "- **Antrean Kritis (> 45 Menit):** Jumlah kejadian antrean yang melampaui ambang batas toleransi operasional.\n"
            "- **Hub & Shift Terpadat:** Mengidentifikasi lokasi gudang dan jadwal shift kerja dengan rata rata antrean terlama.\n\n"
            "**2. Penjelasan Visualisasi pada Modul Ini:**\n"
            "- **Rata Rata Waktu Tunggu per Fasilitas Hub (Grafik Batang Horizontal):** Menampilkan perbandingan durasi antrean antar gudang lengkap dengan garis batas merah 45 menit (warna merah menandakan melewati batas, kuning mendekati batas, dan hijau normal).\n"
            "- **Peta Panas Antrean Hub vs Shift (Heatmap):** Menampilkan intensitas durasi tunggu (menit) pada setiap kombinasi lokasi hub dan shift kerja (Pagi, Siang, Malam). Warna semakin merah menandakan titik kemacetan bongkar muat terparah.\n"
            "- **Pola Waktu Tunggu per Jam (Grafik Garis):** Memanfaatkan dimensi waktu 24 jam untuk mendeteksi jam kedatangan armada dengan antrean terpanjang.\n"
            "- **Tabel Ringkasan Antrean per Hub:** Merangkum statistik tiap fasilitas hub lengkap dengan opsi pengurutan dan tombol unduh CSV."
        )
