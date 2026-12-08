"""
Module 4: Fleet Utilization & Mechanical Risk (Analisis Utilisasi & Risiko Armada)
Scatter Plot (Utilization vs Mechanical Risk), Commodity Treemap, and Details-on-Demand CSV Table.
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


def render_fleet_risk(df: pd.DataFrame) -> None:
    render_page_header(
        title="Utilisasi dan Risiko Armada",
        subtitle="Evaluasi beban muatan kargo, utilisasi kapasitas aset truk, serta korelasinya terhadap risiko kerusakan mesin.",
        pill_text="Modul 4 • Armada dan Risiko",
        variant="fleet",
    )

    render_filter_status_banner(df, page_key="fleet")

    if df.empty:
        st.warning("Tidak ada data armada untuk filter terpilih. Silakan klik 'Hapus Filter' atau 'Atur Ulang Filter'.")
        return

    avg_util = df["Asset_Utilization_Percentage"].mean()
    mech_issues = int(df["Is_Mechanical_Issue_Flag"].sum())
    high_load_trips = int((df["Asset_Utilization_Percentage"] >= 90.0).sum())
    active_trucks = int(df["Asset_ID"].nunique())

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        render_kpi_card(
            label="Rata Rata Utilisasi Armada",
            value=f"{avg_util:.1f}%",
            badge_text="Kapasitas Muatan",
            badge_tone="blue",
            icon="kpi_utilization",
            featured=True,
        )
    with c2:
        render_kpi_card(
            label="Insiden Kerusakan Mekanis",
            value=f"{mech_issues:,}",
            badge_text=f"{(mech_issues / len(df) * 100):.1f}% Trip",
            badge_tone="red",
            icon="kpi_mech_issue",
        )
    with c3:
        render_kpi_card(
            label="Trip Utilisasi Kritis (>=90%)",
            value=f"{high_load_trips:,}",
            badge_text="Utilisasi Kritis",
            badge_tone="yellow",
            icon="kpi_high_load",
        )
    with c4:
        render_kpi_card(
            label="Unit Armada Aktif",
            value=f"{active_trucks} Truk",
            badge_text="Beroperasi",
            badge_tone="green",
            icon="kpi_active_fleet",
        )

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    col_scat, col_tree = st.columns([1.2, 1.0], gap="medium")

    with col_scat:
        with st.container(border=True):
            st.markdown('<div class="card-title">Insiden Kerusakan Mekanis per Unit Truk</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Diurutkan dari unit paling rentan rusak menurut tingkat risiko muatan</div>', unsafe_allow_html=True)

            risk_map = {"High": "Tinggi", "Medium": "Sedang", "Low": "Rendah", "Minimal": "Minimal"}
            truck_agg = (
                df.groupby(["Asset_ID", "Truck_Type", "Mechanical_Risk_Level"], as_index=False)
                .agg(
                    Avg_Util=("Asset_Utilization_Percentage", "mean"),
                    Mech_Issues=("Is_Mechanical_Issue_Flag", "sum"),
                    Total_Trips=("Delivery_Count", "sum"),
                )
            )
            truck_agg["Tingkat_Risiko"] = truck_agg["Mechanical_Risk_Level"].map(risk_map).fillna(truck_agg["Mechanical_Risk_Level"])
            truck_agg["Avg_Util"] = truck_agg["Avg_Util"].round(1)

            truck_order = (
                truck_agg.groupby("Asset_ID")["Mech_Issues"]
                .sum()
                .sort_values(ascending=False)
                .index.tolist()
            )

            fig_bar_risk = px.bar(
                truck_agg,
                x="Mech_Issues",
                y="Asset_ID",
                color="Tingkat_Risiko",
                text="Mech_Issues",
                orientation="h",
                barmode="stack",
                category_orders={
                    "Asset_ID": truck_order,
                    "Tingkat_Risiko": ["Tinggi", "Sedang", "Rendah", "Minimal"],
                },
                color_discrete_map={
                    "Tinggi": GOOGLE_RED,
                    "Sedang": GOOGLE_YELLOW,
                    "Rendah": GOOGLE_BLUE,
                    "Minimal": GOOGLE_GREEN,
                },
                custom_data=["Truck_Type", "Avg_Util", "Total_Trips", "Tingkat_Risiko"],
                labels={
                    "Asset_ID": "Unit Truk",
                    "Mech_Issues": "Jumlah Insiden Mekanis",
                    "Tingkat_Risiko": "Risiko Muatan",
                },
            )
            fig_bar_risk.update_traces(
                marker=dict(cornerradius=5),
                textposition="inside",
                insidetextanchor="middle",
                textangle=0,
                textfont=dict(color="#FFFFFF", size=11, family="Inter, Segoe UI, sans-serif"),
                hovertemplate=(
                    "<b>%{y}</b> (%{customdata[0]})<br>"
                    "Risiko Muatan: <b>%{customdata[3]}</b><br>"
                    "Insiden Mekanis: <b>%{x:,} kali</b><br>"
                    "Total Trip: %{customdata[2]:,} perjalanan<br>"
                    "Rata Rata Utilisasi: %{customdata[1]:.1f}%<extra></extra>"
                ),
            )
            apply_plotly_theme(fig_bar_risk, height=350)
            fig_bar_risk.update_yaxes(title_text="", automargin=True)
            fig_bar_risk.update_xaxes(title_text="Jumlah Insiden Mekanis")
            st.plotly_chart(fig_bar_risk, use_container_width=True)

    with col_tree:
        with st.container(border=True):
            st.markdown('<div class="card-title">Komposisi Komoditas dan Kelas Beban Muatan</div>', unsafe_allow_html=True)
            st.markdown('<div class="card-subtitle">Distribusi perjalanan menurut kategori kargo, kelas muatan, dan rata rata utilisasi</div>', unsafe_allow_html=True)

            weight_map = {
                "Heavy Load": "Muatan Berat",
                "Medium-Heavy Load": "Muatan Sedang Berat",
                "Medium Load": "Muatan Sedang",
                "Light-Volumetric Load": "Muatan Ringan",
            }
            cargo_df = df.copy()
            cargo_df["Kelas_Muatan_ID"] = cargo_df["Load_Weight_Class"].map(weight_map).fillna(cargo_df["Load_Weight_Class"])
            cargo_agg = (
                cargo_df.groupby(["Cargo_Category", "Kelas_Muatan_ID"], as_index=False)
                .agg(Trips=("Delivery_Count", "sum"), Avg_Util=("Asset_Utilization_Percentage", "mean"))
                .sort_values("Trips", ascending=False)
            )
            total_cargo_trips = max(1, int(cargo_agg["Trips"].sum()))
            cargo_agg["Pct"] = (cargo_agg["Trips"] / total_cargo_trips * 100.0).round(1)

            short_cat_map = {
                "Material Konstruksi & Mesin Berat": "Material Konstruksi<br>& Mesin Berat",
                "Tekstil, Garmen & Paket Ekspedisi": "Tekstil, Garmen &<br>Paket Ekspedisi",
                "Suku Cadang Otomotif & Elektronik": "Suku Cadang Otomotif<br>& Elektronik",
                "Barang Konsumsi / Retail FMCG": "Barang Konsumsi /<br>Retail FMCG",
            }
            cargo_agg["Label_Display"] = cargo_agg["Cargo_Category"].map(short_cat_map).fillna(cargo_agg["Cargo_Category"])

            st.markdown(
                """
                <style>
                .treemaplayer g.slice:first-child:not(:only-child) path.surface {
                    stroke: none !important;
                    stroke-width: 0 !important;
                    fill: transparent !important;
                }
                </style>
                """,
                unsafe_allow_html=True,
            )

            treemap_kwargs = dict(
                labels=cargo_agg["Label_Display"],
                parents=[""] * len(cargo_agg),
                values=cargo_agg["Trips"],
                customdata=cargo_agg[["Cargo_Category", "Kelas_Muatan_ID", "Avg_Util", "Pct"]].values,
                pathbar=dict(visible=False),
                tiling=dict(pad=0),
                marker=dict(
                    colors=cargo_agg["Avg_Util"],
                    cmin=60.0,
                    cmax=98.0,
                    colorscale=[[0.0, "#81C995"], [0.5, "#FDD663"], [1.0, "#F28B82"]],
                    colorbar=dict(title="Utilisasi (%)", thickness=12, len=0.86),
                    pad=dict(t=0, l=0, r=0, b=0),
                    line=dict(width=3, color="#FFFFFF"),
                    cornerradius=10,
                ),
                texttemplate=(
                    "<b>%{label}</b><br>"
                    "<span style='font-size:13px;'>%{customdata[1]}</span><br><br>"
                    "<b style='font-size:16px;'>%{value:,} trip</b> (%{customdata[3]:.1f}%)<br>"
                    "Utilisasi: %{customdata[2]:.1f}%"
                ),
                textposition="middle center",
                textfont=dict(size=14, color="#111827", family="Inter, Segoe UI, sans-serif"),
                insidetextfont=dict(size=14, color="#111827", family="Inter, Segoe UI, sans-serif"),
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Kelas Beban: <b>%{customdata[1]}</b><br>"
                    "Total Perjalanan: <b>%{value:,} trip</b> (%{customdata[3]:.1f}%)<br>"
                    "Rata Rata Utilisasi: <b>%{customdata[2]:.1f}%</b><extra></extra>"
                ),
            )
            def _util_hex(val: float) -> str:
                t = max(0.0, min(1.0, (float(val) - 60.0) / 38.0))
                if t <= 0.5:
                    u = t / 0.5
                    c0, c1 = (0x81, 0xC9, 0x95), (0xFD, 0xD6, 0x63)
                else:
                    u = (t - 0.5) / 0.5
                    c0, c1 = (0xFD, 0xD6, 0x63), (0xF2, 0x8B, 0x82)
                r = int(round(c0[0] + (c1[0] - c0[0]) * u))
                g = int(round(c0[1] + (c1[1] - c0[1]) * u))
                b = int(round(c0[2] + (c1[2] - c0[2]) * u))
                return f"#{r:02X}{g:02X}{b:02X}"

            if len(cargo_agg) > 1:
                treemap_kwargs["root"] = dict(color="rgba(255,255,255,0)")
            else:
                treemap_kwargs["root"] = dict(color=_util_hex(cargo_agg["Avg_Util"].iloc[0]))

            fig_tree = go.Figure(go.Treemap(**treemap_kwargs))
            apply_plotly_theme(fig_tree, height=355)
            fig_tree.update_layout(
                margin=dict(l=0, r=4, t=2, b=0),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_tree, use_container_width=True)

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="card-title">Tabel Detail Riwayat Operasional Armada</div>', unsafe_allow_html=True)
        detail_cols = [
            "Departure_Timestamp",
            "Asset_ID",
            "Truck_Type",
            "Corridor_Code",
            "Cargo_Category",
            "Traffic_Status",
            "SLA_Status",
            "Asset_Utilization_Percentage",
            "Waiting_Time_Minutes",
            "Delay_Duration_Minutes",
            "Logistics_Delay_Reason",
        ]
        detail_df = df[detail_cols].sort_values("Departure_Timestamp", ascending=False).copy()
        detail_df["Traffic_Status"] = detail_df["Traffic_Status"].map({"Clear": "Lancar", "Heavy": "Padat", "Detour": "Dialihkan"}).fillna(detail_df["Traffic_Status"])
        detail_df["SLA_Status"] = detail_df["SLA_Status"].map({"On Time": "Tepat Waktu", "Delayed": "Terlambat"}).fillna(detail_df["SLA_Status"])
        detail_df["Logistics_Delay_Reason"] = detail_df["Logistics_Delay_Reason"].map({
            "Weather": "Cuaca Ekstrem",
            "Traffic": "Kemacetan",
            "Mechanical Failure": "Kerusakan Mekanis",
            "None": "Tepat Waktu",
            "Unknown": "Lainnya",
        }).fillna(detail_df["Logistics_Delay_Reason"])
        detail_df = detail_df.rename(
            columns={
                "Departure_Timestamp": "Waktu Berangkat",
                "Asset_ID": "ID Truk",
                "Truck_Type": "Tipe Truk",
                "Corridor_Code": "Koridor",
                "Cargo_Category": "Kategori Kargo",
                "Traffic_Status": "Kondisi Lalu Lintas",
                "SLA_Status": "Status Ketepatan",
                "Asset_Utilization_Percentage": "Utilisasi (%)",
                "Waiting_Time_Minutes": "Waktu Tunggu (Menit)",
                "Delay_Duration_Minutes": "Keterlambatan (Menit)",
                "Logistics_Delay_Reason": "Alasan Keterlambatan",
            }
        )
        st.dataframe(detail_df, use_container_width=True, hide_index=True, height=280)
        st.download_button(
            label="Unduh Riwayat Detail Armada (CSV)",
            data=detail_df.to_csv(index=False).encode("utf-8"),
            file_name="riwayat_operasional_armada_mif.csv",
            mime="text/csv",
        )

    st.markdown("<div style='height: 0.5rem;'></div>", unsafe_allow_html=True)
    with st.expander("Panduan Definisi Indikator dan Cara Membaca Visualisasi Armada"):
        st.markdown(
            "**1. Indikator Kinerja Utama (Kartu KPI):**\n"
            "- **Rata Rata Utilisasi Armada:** Persentase keterisian kapasitas muatan truk terhadap daya angkut maksimalnya (rentang operasional 60% sampai 100%).\n"
            "- **Insiden Kerusakan Mekanis:** Total kejadian gangguan mesin atau mogok selama perjalanan.\n"
            "- **Trip Utilisasi Kritis (>= 90%):** Jumlah perjalanan lintas seluruh kategori kargo yang memanfaatkan kapasitas angkut truk mencapai 90% ke atas.\n"
            "- **Unit Armada Aktif:** Jumlah unik unit truk yang beroperasi pada periode terpilih.\n\n"
            "**2. Penjelasan Visualisasi pada Modul Ini:**\n"
            "- **Insiden Kerusakan Mekanis per Unit Truk (Grafik Batang Bertumpuk):** Mengurutkan unit truk dari yang paling sering rusak di baris atas. Angka di dalam warna menunjukkan jumlah insiden menurut kelas risiko muatan (Merah Tinggi, Kuning Sedang, Biru Rendah, Hijau Minimal). Arahkan kursor untuk melihat *Total Trip* (total perjalanan pada kelas risiko tersebut).\n"
            "- **Komposisi Komoditas dan Kelas Beban (Treemap):** Luas kotak mencerminkan jumlah perjalanan tiap kategori kargo, sedangkan gradasi warna mencerminkan rata rata tingkat utilisasinya.\n"
            "- **Tabel Detail Riwayat Operasional Armada:** Menyajikan data transaksi per perjalanan lengkap dengan fitur pencarian, pengurutan, dan unduh berkas CSV."
        )
