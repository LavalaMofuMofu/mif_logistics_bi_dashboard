"""
Gold Star Schema Data Loader & Global Reactive Sidebar Filters.
Reads solely from the 9-table Kimball Star Schema in data/lake/gold/.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent.parent.parent
BRONZE_DIR = BASE_DIR / "data" / "lake" / "bronze"
SILVER_DIR = BASE_DIR / "data" / "lake" / "silver"
GOLD_DIR = BASE_DIR / "data" / "lake" / "gold"
LOG_DIR = BASE_DIR / "logs"

DEFAULT_PG_URL = "postgresql+psycopg2://mif_admin:mif_secret_2026@localhost:5432/mif_logistics_dwh"


@st.cache_resource(ttl=300)
def _get_postgres_engine():
    """Return a verified SQLAlchemy engine for PostgreSQL 16 if reachable, else None."""
    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        return None

    db_url = os.getenv("DWH_DB_URL", DEFAULT_PG_URL)
    try:
        engine = create_engine(db_url, connect_args={"connect_timeout": 2}, pool_pre_ping=True)
        with engine.connect() as conn:
            cnt = conn.execute(text('SELECT COUNT(*) FROM "FactShipmentDelivery"')).scalar()
            if cnt and int(cnt) > 0:
                return engine
    except Exception:
        return None
    return None


def get_active_data_source() -> str:
    """Return human-readable label of active DWH backend (PostgreSQL 16 vs Gold Parquet)."""
    return "PostgreSQL 16 DWH" if _get_postgres_engine() is not None else "Gold Parquet (9 Tabel)"


@st.cache_data(ttl=3600)
def load_bronze_raw() -> pd.DataFrame:
    """Load immutable Bronze snapshot of raw logistics dataset for Data Quality comparison."""
    bronze_file = BRONZE_DIR / "smart_logistics_enriched_dataset.parquet"
    if bronze_file.exists():
        return pd.read_parquet(bronze_file)
    return pd.DataFrame()


@st.cache_data(ttl=600)
def load_etl_log_text(max_lines: int = 40) -> str:
    """Read tail lines of logs/etl_pipeline.log for ETL audit transparency."""
    log_file = LOG_DIR / "etl_pipeline.log"
    if log_file.exists():
        lines = log_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        return "\n".join(lines[-max_lines:])
    return "Belum ada log eksekusi ETL yang tercatat."


@st.cache_data(ttl=3600)
def load_star_schema() -> Dict[str, pd.DataFrame]:
    """Load all 9 Star Schema tables from PostgreSQL 16 DWH when available, else Gold Parquet."""
    tables = [
        "DimDate",
        "DimTimeOfDay",
        "DimTruck",
        "DimRoute",
        "DimCargo",
        "DimHub",
        "FactShipmentDelivery",
        "FactHubDwellTime",
        "FactFleetUtilization",
    ]
    engine = _get_postgres_engine()
    if engine is not None:
        try:
            with engine.connect() as conn:
                return {t: pd.read_sql(f'SELECT * FROM "{t}"', conn) for t in tables}
        except Exception:
            pass
    return {t: pd.read_parquet(GOLD_DIR / f"{t}.parquet") for t in tables}


@st.cache_data(ttl=3600)
def load_audit_metadata() -> dict:
    """Load ETL audit summary for data freshness indicator (Nielsen H1)."""
    audit_file = GOLD_DIR / "etl_execution_audit_log.json"
    if audit_file.exists():
        with open(audit_file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


@st.cache_data(ttl=3600)
def get_joined_analytical_view() -> pd.DataFrame:
    """
    Read unified analytical mart view from PostgreSQL 16 (vw_logistics_analytical_mart)
    when available, or join the 9 Gold Star Schema Parquet tables directly.
    """
    engine = _get_postgres_engine()
    if engine is not None:
        try:
            with engine.connect() as conn:
                df_pg = pd.read_sql("SELECT * FROM vw_logistics_analytical_mart", conn)
                df_pg["Full_Date"] = pd.to_datetime(df_pg["Full_Date"])
                for num_col in [
                    "Planned_Duration_Hours",
                    "Actual_Duration_Hours",
                    "Delay_Duration_Minutes",
                    "Asset_Utilization_Percentage",
                    "Standard_Distance_KM",
                    "Max_Payload_Ton",
                ]:
                    if num_col in df_pg.columns:
                        df_pg[num_col] = pd.to_numeric(df_pg[num_col], errors="coerce")
                return df_pg
        except Exception:
            pass

    schema = load_star_schema()

    df = (
        schema["FactShipmentDelivery"]
        .merge(schema["DimDate"], on="Date_SK", how="left")
        .merge(schema["DimTimeOfDay"], on="Time_SK", how="left")
        .merge(schema["DimTruck"][["Truck_SK", "Asset_ID", "Truck_Type", "Max_Payload_Ton"]], on="Truck_SK", how="left")
        .merge(
            schema["DimRoute"][[
                "Route_SK", "Corridor_Code", "Origin_City", "Destination_City",
                "Route_Category", "Standard_Distance_KM"
            ]],
            on="Route_SK",
            how="left",
        )
        .merge(
            schema["DimCargo"][["Cargo_SK", "Commodity_Code", "Cargo_Category", "Load_Weight_Class", "Mechanical_Risk_Level"]],
            on="Cargo_SK",
            how="left",
        )
        .merge(
            schema["FactHubDwellTime"][["Dwell_Fact_ID", "Hub_SK", "Waiting_Time_Minutes", "Is_Severe_Dwell_Flag"]],
            left_on="Shipment_Fact_ID",
            right_on="Dwell_Fact_ID",
            how="left",
        )
        .merge(
            schema["DimHub"][["Hub_SK", "Hub_Name", "City", "Province", "Hub_Type"]],
            on="Hub_SK",
            how="left",
        )
        .merge(
            schema["FactFleetUtilization"][[
                "Fleet_Fact_ID", "Traffic_Status", "Asset_Utilization_Percentage",
                "Is_Detour_Flag", "Is_Mechanical_Issue_Flag"
            ]],
            left_on="Shipment_Fact_ID",
            right_on="Fleet_Fact_ID",
            how="left",
        )
    )
    df["Full_Date"] = pd.to_datetime(df["Full_Date"])
    return df


def render_global_sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """
    Render sleek, compact reactive sidebar filters with empty=All multiselects,
    segmented SLA toggle, live row-count badge, 1-click Reset (Nielsen H3),
    and a clean DWH status footer card.
    """
    with st.sidebar:
        min_date = df["Full_Date"].min().date()
        max_date = df["Full_Date"].max().date()

        if "reset_counter" not in st.session_state:
            st.session_state.reset_counter = 0

        rc = st.session_state.reset_counter

        st.markdown(
            """
            <div class="filter-section-header">
                <span class="filter-section-dot"></span>
                <span class="filter-section-title">Filter Analitik Global</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        date_range = st.date_input(
            "Rentang Tanggal",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
            key=f"filter_date_{rc}",
        )

        corridors = sorted(df["Corridor_Code"].dropna().unique())
        sel_corridors = st.multiselect(
            "Koridor Rute",
            options=corridors,
            default=[],
            placeholder=f"Semua Koridor ({len(corridors)} Rute)",
            key=f"filter_corridor_{rc}",
        )

        cargos = sorted(df["Cargo_Category"].dropna().unique())
        sel_cargos = st.multiselect(
            "Kategori Komoditas",
            options=cargos,
            default=[],
            placeholder=f"Semua Komoditas ({len(cargos)} Kategori)",
            key=f"filter_cargo_{rc}",
        )

        sla_choice = st.segmented_control(
            "Status Ketepatan",
            options=["Semua", "Tepat Waktu", "Terlambat"],
            default="Semua",
            selection_mode="single",
            key=f"filter_sla_{rc}",
            width="stretch",
        ) or "Semua"

        # Compute filtered view so we can display live matched count badge
        filtered = df.copy()
        active_filter_tags = []
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start_d, end_d = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
            filtered = filtered[(filtered["Full_Date"] >= start_d) & (filtered["Full_Date"] <= end_d)]
            if date_range[0] != min_date or date_range[1] != max_date:
                active_filter_tags.append(
                    f"Tanggal: {date_range[0].strftime('%d/%m/%Y')} sampai {date_range[1].strftime('%d/%m/%Y')}"
                )
        if sel_corridors:
            filtered = filtered[filtered["Corridor_Code"].isin(sel_corridors)]
            if len(sel_corridors) == len(corridors):
                lbl_cor = f"Semua ({len(corridors)})"
            elif len(sel_corridors) <= 2:
                lbl_cor = ", ".join(sel_corridors)
            else:
                lbl_cor = f"{sel_corridors[0]}, {sel_corridors[1]} (+{len(sel_corridors) - 2})"
            active_filter_tags.append(f"Koridor: {lbl_cor}")
        if sel_cargos:
            filtered = filtered[filtered["Cargo_Category"].isin(sel_cargos)]
            short_cargo_map = {
                "Barang Konsumsi / Retail FMCG": "FMCG",
                "Material Konstruksi & Mesin Berat": "Konstruksi & Mesin",
                "Suku Cadang Otomotif & Elektronik": "Otomotif & Elektronik",
                "Tekstil, Garmen & Paket Ekspedisi": "Tekstil & Paket",
            }
            short_sel = [short_cargo_map.get(c, c) for c in sel_cargos]
            if len(sel_cargos) == len(cargos):
                lbl_car = f"Semua ({len(cargos)})"
            elif len(short_sel) <= 2:
                lbl_car = ", ".join(short_sel)
            else:
                lbl_car = f"{short_sel[0]}, {short_sel[1]} (+{len(short_sel) - 2})"
            active_filter_tags.append(f"Komoditas: {lbl_car}")
        if sla_choice == "Tepat Waktu":
            filtered = filtered[filtered["SLA_Status"] == "On Time"]
            active_filter_tags.append("Status: Tepat Waktu")
        elif sla_choice == "Terlambat":
            filtered = filtered[filtered["SLA_Status"] == "Delayed"]
            active_filter_tags.append("Status: Terlambat")

        st.session_state["active_filter_tags"] = active_filter_tags
        st.session_state["total_dwh_rows"] = len(df)

        active_count = len(filtered)
        total_count = len(df)
        st.markdown(
            f"""
            <div class="filter-count-pill">
                <span>Menampilkan <b>{active_count:,}</b> dari {total_count:,} trip</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        reset_label = (
            f"Hapus Semua Filter ({len(active_filter_tags)} Aktif)"
            if active_filter_tags
            else "Atur Ulang Filter"
        )
        if st.button(
            reset_label,
            icon=":material/restart_alt:",
            key=f"btn_reset_{rc}",
            type="primary" if active_filter_tags else "secondary",
            width="stretch",
        ):
            st.session_state.reset_counter += 1
            st.rerun()

        audit = load_audit_metadata()
        if audit:
            ts = audit.get("execution_timestamp", "Belum tercatat")
            ok = audit.get("reconciliation_passed", False)
            dot_color = "#34A853" if ok else "#EA4335"
            status_txt = "Validasi DWH Sesuai" if ok else "Perlu Pemeriksaan"
            src_label = get_active_data_source()
            st.markdown(
                f"""
                <div class="sidebar-dwh-card">
                    <div class="sidebar-dwh-status">
                        <span style="width:8px; height:8px; border-radius:50%; background:{dot_color}; display:inline-block;"></span>
                        <span>{status_txt}</span>
                    </div>
                    <div class="sidebar-dwh-time">Sumber: {src_label}</div>
                    <div class="sidebar-dwh-time">Pembaruan: {ts}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    return filtered


def render_filter_status_banner(df: pd.DataFrame, page_key: str) -> None:
    """
    Display an active filter summary bar with a 1-click clear button (H1, H3)
    and a small-sample caution banner when fewer than 10 trips match (H5).
    """
    tags = st.session_state.get("active_filter_tags", [])
    total_rows = st.session_state.get("total_dwh_rows", len(df))

    if tags:
        chips_html = "".join(f'<span class="active-filter-chip">{t}</span>' for t in tags)
        col_bar, col_btn = st.columns([5.4, 1.2], gap="small", vertical_alignment="center")
        with col_bar:
            st.markdown(
                f"""
                <div class="active-filter-bar">
                    <span class="active-filter-label">Filter Aktif ({len(df):,} dari {total_rows:,} trip):</span>
                    {chips_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_btn:
            if st.button(
                "Hapus Filter",
                icon=":material/close:",
                key=f"btn_clear_top_{page_key}_{st.session_state.get('reset_counter', 0)}",
                width="stretch",
            ):
                st.session_state.reset_counter = st.session_state.get("reset_counter", 0) + 1
                st.rerun()
        st.markdown("<div style='height: 0.45rem;'></div>", unsafe_allow_html=True)

    if 0 < len(df) < 10:
        st.markdown(
            f"""
            <div class="small-sample-alert">
                <b>Perhatian Sampel Kecil:</b> Kombinasi filter saat ini hanya menyisakan <b>{len(df)} trip</b> (kurang dari 10 trip).
                Nilai persentase dan rata rata KPI pada sampel sangat kecil dapat kurang representatif secara statistik.
            </div>
            """,
            unsafe_allow_html=True,
        )
