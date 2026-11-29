"""
Gold Star Schema Data Loader & Global Reactive Sidebar Filters.
Reads solely from the 9-table Kimball Star Schema in data/lake/gold/.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent.parent.parent
BRONZE_DIR = BASE_DIR / "data" / "lake" / "bronze"
SILVER_DIR = BASE_DIR / "data" / "lake" / "silver"
GOLD_DIR = BASE_DIR / "data" / "lake" / "gold"
LOG_DIR = BASE_DIR / "logs"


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
    """Load all 9 Star Schema Parquet tables from the Gold Data Lake zone."""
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
    Join the 3 Core Fact Tables with Conformed Dimensions to provide
    a unified analytical mart view while preserving 100% Star Schema lineage.
    """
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
        if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
            start_d, end_d = pd.to_datetime(date_range[0]), pd.to_datetime(date_range[1])
            filtered = filtered[(filtered["Full_Date"] >= start_d) & (filtered["Full_Date"] <= end_d)]
        if sel_corridors:
            filtered = filtered[filtered["Corridor_Code"].isin(sel_corridors)]
        if sel_cargos:
            filtered = filtered[filtered["Cargo_Category"].isin(sel_cargos)]
        if sla_choice == "Tepat Waktu":
            filtered = filtered[filtered["SLA_Status"] == "On Time"]
        elif sla_choice == "Terlambat":
            filtered = filtered[filtered["SLA_Status"] == "Delayed"]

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

        if st.button(
            "Atur Ulang Filter",
            icon=":material/restart_alt:",
            key=f"btn_reset_{rc}",
            width="stretch",
        ):
            st.session_state.reset_counter += 1
            st.rerun()

        audit = load_audit_metadata()
        if audit:
            ts = audit.get("execution_timestamp", "-")
            ok = audit.get("reconciliation_passed", False)
            dot_color = "#34A853" if ok else "#EA4335"
            status_txt = "Validasi DWH Sesuai" if ok else "Perlu Pemeriksaan"
            st.markdown(
                f"""
                <div class="sidebar-dwh-card">
                    <div class="sidebar-dwh-status">
                        <span style="width:8px; height:8px; border-radius:50%; background:{dot_color}; display:inline-block;"></span>
                        <span>{status_txt}</span>
                    </div>
                    <div class="sidebar-dwh-time">Pembaruan: {ts}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    return filtered
