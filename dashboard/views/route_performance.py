"""
Module 2: Delivery & Route Performance (Analisis Pengiriman & Rute)
Planned vs Actual Duration (Grouped Bar), Delay Reason Donut, and Route Table.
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


def render_route_performance(df: pd.DataFrame) -> None:
    render_page_header(
        title="Analisis Pengiriman dan Rute",
        subtitle="Evaluasi selisih durasi tempuh, dampak pengalihan rute arteri, dan distribusi faktor keterlambatan.",
        pill_text="Modul 2 • Performa Koridor",
        variant="route",
    )

    render_filter_status_banner(df, page_key="route")

    if df.empty:
        st.warning("Tidak ada data pengiriman untuk filter terpilih. Silakan klik 'Hapus Filter' atau 'Atur Ulang Filter'.")
        return

    avg_planned = df["Planned_Duration_Hours"].mean()
    avg_actual = df["Actual_Duration_Hours"].mean()
    detour_rate = df["Is_Detour_Flag"].mean() * 100.0
    delayed_count = int(df["Is_Delayed_Flag"].sum())

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        render_kpi_card(
            label="Rata Rata Durasi Rencana",
            value=f"{avg_planned:.2f} Jam",
            badge_text="Acuan Estimasi",
            badge_tone="blue",
            icon="kpi_planned_dur",
            featured=True,
        )
    with c2:
        diff_hrs = avg_actual - avg_planned
        render_kpi_card(
            label="Rata Rata Durasi Aktual",
            value=f"{avg_actual:.2f} Jam",
            badge_text=f"+{diff_hrs:.2f} Jam",
            badge_tone="red" if diff_hrs > 0.5 else "yellow",
            icon="kpi_actual_dur",
        )
    with c3:
        render_kpi_card(
            label="Rasio Pengalihan Rute",
            value=f"{detour_rate:.1f}%",
            badge_text=f"{int(df['Is_Detour_Flag'].sum())} Trip",
            badge_tone="yellow",
            icon="kpi_detour",
        )
    with c4:
        render_kpi_card(
            label="Total Pengiriman Terlambat",
            value=f"{delayed_count:,}",
            badge_text=f"{(delayed_count / len(df) * 100):.1f}%",
            badge_tone="red",
            icon="kpi_delayed_total",
        )

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    col_left, col_right = st.columns([1.45, 1.0], gap="medium")

    with col_left:
        with st.container(border=True):
            st.markdown('<div class="card-title">Perbandingan Durasi Rencana vs Aktual per Koridor</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Deteksi koridor rute dengan selisih waktu tempuh terbesar (dalam Jam)</div>', unsafe_allow_html=True)

            route_dur = (
                df.groupby("Corridor_Code", as_index=False)
                .agg(
                    Planned=("Planned_Duration_Hours", "mean"),
                    Actual=("Actual_Duration_Hours", "mean"),
                )
                .sort_values("Actual", ascending=False)
            )

            fig_bar = go.Figure()
            fig_bar.add_trace(
                go.Bar(
                    x=route_dur["Corridor_Code"],
                    y=route_dur["Planned"].round(2),
                    name="Durasi Rencana (Jam)",
                    marker=dict(color="#D1D5DB", cornerradius=8),
                    hovertemplate="<b>%{x}</b><br>Rencana: %{y:.2f} Jam<extra></extra>",
                )
            )
            fig_bar.add_trace(
                go.Bar(
                    x=route_dur["Corridor_Code"],
                    y=route_dur["Actual"].round(2),
                    name="Durasi Aktual (Jam)",
                    marker=dict(color=GOOGLE_BLUE, cornerradius=8),
                    hovertemplate="<b>%{x}</b><br>Aktual: %{y:.2f} Jam<extra></extra>",
                )
            )
            fig_bar.update_layout(barmode="group", bargap=0.22)
            apply_plotly_theme(fig_bar, height=340)
            fig_bar.update_xaxes(automargin=True)
            fig_bar.update_yaxes(title_text="Durasi (Jam)", automargin=True)
            st.plotly_chart(fig_bar, use_container_width=True)

    with col_right:
        with st.container(border=True):
            st.markdown('<div class="card-title">Distribusi Faktor Keterlambatan</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Proporsi penyebab khusus pada perjalanan berstatus terlambat</div>', unsafe_allow_html=True)

            delayed_only = df[df["Is_Delayed_Flag"] == 1]
            if delayed_only.empty:
                st.info("Seluruh perjalanan pada filter aktif berstatus Tepat Waktu sehingga tidak terdapat faktor keterlambatan.")
            else:
                reason_map = {
                    "Weather": "Cuaca Ekstrem",
                    "Traffic": "Kemacetan",
                    "Mechanical Failure": "Kerusakan Mekanis",
                    "None": "Tidak Tercatat",
                    "Unknown": "Lainnya",
                }
                reason_df = (
                    delayed_only["Logistics_Delay_Reason"]
                    .map(reason_map)
                    .fillna(delayed_only["Logistics_Delay_Reason"])
                    .value_counts()
                    .reset_index()
                )
                reason_df.columns = ["Alasan", "Jumlah"]
                reason_colors = {
                    "Cuaca Ekstrem": GOOGLE_BLUE,
                    "Kemacetan": GOOGLE_YELLOW,
                    "Kerusakan Mekanis": GOOGLE_RED,
                    "Lainnya": "#9CA3AF",
                    "Tidak Tercatat": "#CBD5E1",
                }
                fig_reason = px.pie(
                    reason_df,
                    names="Alasan",
                    values="Jumlah",
                    hole=0.60,
                    color="Alasan",
                    color_discrete_map=reason_colors,
                )
                fig_reason.update_traces(
                    textposition="inside",
                    textinfo="percent",
                    insidetextorientation="horizontal",
                    textfont=dict(color="#FFFFFF", size=12, family="Inter, Segoe UI, sans-serif"),
                    hovertemplate="<b>%{label}</b><br>Jumlah Trip: %{value:,}<br>Proporsi: %{percent}<extra></extra>",
                )
                apply_plotly_theme(fig_reason, height=340)
                fig_reason.update_layout(
                    margin=dict(l=8, r=8, t=10, b=52),
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.06,
                        xanchor="center",
                        x=0.5,
                        font=dict(size=11),
                    ),
                    annotations=[
                        dict(
                            text=f"<b>{len(delayed_only):,}</b><br><span style='font-size:11px;color:#6B7280'>Terlambat</span>",
                            x=0.5,
                            y=0.5,
                            font=dict(size=18, color="#111827", family="Inter, Segoe UI, sans-serif"),
                            showarrow=False,
                        )
                    ],
                )
                st.plotly_chart(fig_reason, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="card-title">Dampak Kondisi Jalur terhadap Rata Rata Keterlambatan</div>', unsafe_allow_html=True)
        st.markdown('<div class="card-subtitle">Perbandingan rata rata keterlambatan (Menit) antara jalur tol lancar, padat, dan rute pengalihan arteri</div>', unsafe_allow_html=True)

        traffic_map = {"Clear": "Lancar", "Heavy": "Padat", "Detour": "Dialihkan"}
        t_df = df.copy()
        t_df["Kondisi_Jalur"] = t_df["Traffic_Status"].map(traffic_map).fillna(t_df["Traffic_Status"])
        impact_agg = (
            t_df.groupby("Kondisi_Jalur", as_index=False)
            .agg(
                Avg_Delay=("Delay_Duration_Minutes", "mean"),
                Total_Trips=("Delivery_Count", "sum"),
                Delayed=("Is_Delayed_Flag", "sum"),
            )
        )
        impact_agg["Avg_Delay"] = impact_agg["Avg_Delay"].round(1)
        impact_agg["OTDR_Pct"] = ((1 - impact_agg["Delayed"] / impact_agg["Total_Trips"]) * 100).round(1)

        order_lbl = ["Lancar", "Padat", "Dialihkan"]
        impact_agg["order"] = impact_agg["Kondisi_Jalur"].apply(lambda x: order_lbl.index(x) if x in order_lbl else 9)
        impact_agg = impact_agg.sort_values("order")
        bar_colors = {"Lancar": GOOGLE_GREEN, "Padat": GOOGLE_YELLOW, "Dialihkan": GOOGLE_RED}

        fig_impact = go.Figure(
            go.Bar(
                x=impact_agg["Kondisi_Jalur"],
                y=impact_agg["Avg_Delay"],
                marker=dict(color=[bar_colors.get(k, GOOGLE_BLUE) for k in impact_agg["Kondisi_Jalur"]], cornerradius=8),
                text=impact_agg["Avg_Delay"].apply(lambda v: f"{v:.1f} Menit"),
                textposition="outside",
                customdata=impact_agg[["Total_Trips", "OTDR_Pct"]],
                hovertemplate="<b>%{x}</b><br>Rata Keterlambatan: %{y:.1f} Menit<br>Total Trip: %{customdata[0]}<br>Ketepatan SLA: %{customdata[1]:.1f}%<extra></extra>",
            )
        )
        apply_plotly_theme(fig_impact, height=270)
        fig_impact.update_yaxes(
            range=[0, max(30, impact_agg["Avg_Delay"].max() * 1.22)],
            title_text="Rata Keterlambatan (Menit)",
        )
        st.plotly_chart(fig_impact, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="card-title">Ringkasan Kinerja Koridor dan Rute Alternatif</div>', unsafe_allow_html=True)
        summary_tbl = (
            df.groupby(["Corridor_Code", "Origin_City", "Destination_City", "Route_Category"], as_index=False)
            .agg(
                Total_Trips=("Delivery_Count", "sum"),
                Delayed_Trips=("Is_Delayed_Flag", "sum"),
                Detour_Trips=("Is_Detour_Flag", "sum"),
                Avg_Planned_Hrs=("Planned_Duration_Hours", "mean"),
                Avg_Actual_Hrs=("Actual_Duration_Hours", "mean"),
                Avg_Delay_Min=("Delay_Duration_Minutes", "mean"),
            )
        )
        summary_tbl["Ketepatan (%)"] = ((1 - summary_tbl["Delayed_Trips"] / summary_tbl["Total_Trips"]) * 100).round(1)
        summary_tbl[["Avg_Planned_Hrs", "Avg_Actual_Hrs", "Avg_Delay_Min"]] = summary_tbl[
            ["Avg_Planned_Hrs", "Avg_Actual_Hrs", "Avg_Delay_Min"]
        ].round(2)
        route_cat_map = {
            "Interprovincial Central": "Antarprovinsi Tengah",
            "Intercity Express": "Ekspres Antarkota",
            "Trans-Java Mainline": "Utama Trans Jawa",
            "Inter-Island Gateway": "Gerbang Antarpulau",
            "Trans-Java Cross Island": "Lintas Pulau Trans Jawa",
            "Regional Connector": "Penghubung Regional",
        }
        summary_tbl["Route_Category"] = summary_tbl["Route_Category"].map(route_cat_map).fillna(summary_tbl["Route_Category"])
        summary_tbl = summary_tbl.rename(
            columns={
                "Corridor_Code": "Kode Koridor",
                "Origin_City": "Kota Asal",
                "Destination_City": "Kota Tujuan",
                "Route_Category": "Kategori Rute",
                "Total_Trips": "Total Trip",
                "Delayed_Trips": "Terlambat",
                "Detour_Trips": "Dialihkan",
                "Avg_Planned_Hrs": "Rencana (Jam)",
                "Avg_Actual_Hrs": "Aktual (Jam)",
                "Avg_Delay_Min": "Rata Terlambat (Menit)",
            }
        )

        st.dataframe(summary_tbl, use_container_width=True, hide_index=True)
        st.download_button(
            label="Unduh Ringkasan Rute (CSV)",
            data=summary_tbl.to_csv(index=False).encode("utf-8"),
            file_name="ringkasan_performa_rute_mif.csv",
            mime="text/csv",
        )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.expander("Panduan Definisi Indikator dan Cara Membaca Visualisasi Rute"):
        st.markdown(
            "**1. Indikator Kinerja Utama (Kartu KPI):**\n"
            "- **Rata Rata Durasi Rencana & Aktual:** Membandingkan estimasi waktu tempuh standar terhadap realisasi perjalanan aktual di lapangan (dalam jam).\n"
            "- **Rasio Pengalihan Rute:** Persentase perjalanan yang terpaksa keluar dari jalan tol menuju jalur arteri alternatif (*detour*).\n"
            "- **Total Pengiriman Terlambat:** Jumlah perjalanan yang tiba melewati batas estimasi waktu tiba.\n\n"
            "**2. Penjelasan Visualisasi pada Modul Ini:**\n"
            "- **Perbandingan Durasi Rencana vs Aktual per Koridor (Grafik Batang Berkelompok):** Batang abu abu menunjukkan durasi rencana dan batang biru menunjukkan durasi aktual. Semakin jauh selisihnya, semakin tinggi deviasi waktu tempuh koridor tersebut.\n"
            "- **Distribusi Faktor Keterlambatan (Grafik Donat):** Memetakan proporsi penyebab khusus pada perjalanan yang mengalami keterlambatan (*Cuaca Ekstrem*, *Kemacetan*, *Kerusakan Mekanis*, dan *Lainnya*).\n"
            "- **Dampak Kondisi Jalur terhadap Keterlambatan (Grafik Batang):** Membandingkan rata rata menit keterlambatan pada jalur tol lancar, lalu lintas padat, dan rute pengalihan arteri (*detour*).\n"
            "- **Tabel Ringkasan Kinerja Koridor:** Merangkum statistik tiap rute lengkap dengan fitur pengurutan dan tombol unduh berkas CSV."
        )
