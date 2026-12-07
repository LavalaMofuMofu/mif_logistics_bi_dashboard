"""
Medallion ETL Pipeline for PT. MIF Logistics Data Warehouse.
Reads raw CSV sources, applies cleansing/validation/enrichment rules,
outputs the 9-table Kimball Multi-Fact Star Schema (3 Fact + 6 Dim)
in Apache Parquet format to the Gold Data Lake zone, and loads atomically
into PostgreSQL 16 with exponential backoff retry and Gmail SMTP alerting.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import smtplib
import time
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "raw"
BRONZE_DIR = BASE_DIR / "data" / "lake" / "bronze"
SILVER_DIR = BASE_DIR / "data" / "lake" / "silver"
GOLD_DIR = BASE_DIR / "data" / "lake" / "gold"
QUARANTINE_DIR = BASE_DIR / "data" / "lake" / "quarantine"
LOG_DIR = BASE_DIR / "logs"

# Master metadata lookup for Indonesian Trans-Jawa & gateway hubs
PROVINCE_MAP = {
    "Jakarta": ("DKI Jakarta", "Central Distribution Hub", 16),
    "Bandung": ("Jawa Barat", "Regional Transit Hub", 10),
    "Cirebon": ("Jawa Barat", "Regional Transit Hub", 8),
    "Semarang": ("Jawa Tengah", "Central Distribution Hub", 12),
    "Yogyakarta": ("DI Yogyakarta", "Regional Transit Hub", 8),
    "Solo": ("Jawa Tengah", "Regional Transit Hub", 8),
    "Surabaya": ("Jawa Timur", "Central Distribution Hub", 16),
    "Malang": ("Jawa Timur", "Regional Transit Hub", 8),
    "Denpasar": ("Bali", "Regional Transit Hub", 8),
    "Bandar Lampung": ("Lampung", "Regional Transit Hub", 10),
}

ROUTE_DISTANCE_KM = {
    "CR-JKT-BDG": 152.0,
    "CR-JKT-CRB": 225.0,
    "CR-JKT-SMG": 445.0,
    "CR-JKT-SBY": 782.0,
    "CR-BDG-YOG": 428.0,
    "CR-SMG-SLO": 108.0,
    "CR-SMG-SBY": 350.0,
    "CR-SBY-MLG": 96.0,
    "CR-SBY-DPS": 418.0,
    "CR-JKT-LMP": 248.0,
}

TRUCK_SPECS = {
    "CMD-HEAVY-01": ("Wingbox Heavy", 25.0),
    "CMD-AUTO-02": ("Fuso Tronton", 18.0),
    "CMD-FMCG-03": ("Fuso Box", 14.0),
    "CMD-APPRL-04": ("Colt Diesel Double", 8.0),
}


def setup_logger(log_path: Path) -> logging.Logger:
    """Configure dual logging (File Handler + Console Stream Handler)."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("mif_etl_pipeline")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def load_local_env(env_path: Path) -> None:
    """Load key=value pairs from a local .env file without overriding OS env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


def parse_retry_delays(raw_delays: Optional[str]) -> List[int]:
    """Parse comma-separated backoff delays in seconds (default: 5, 15, 45)."""
    default_delays = [5, 15, 45]
    if not raw_delays:
        return default_delays
    parsed: List[int] = []
    for token in raw_delays.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            sec = int(float(token))
            if sec >= 0:
                parsed.append(sec)
        except ValueError:
            return default_delays
    return parsed if parsed else default_delays


def send_email_alert(
    subject: str,
    body: str,
    severity: str,
    logger: logging.Logger,
) -> bool:
    """
    Send an automated email alert via Gmail SMTP (STARTTLS port 587).
    Safely skips if SMTP credentials are not configured in environment/.env.
    """
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()
    alert_to = os.getenv("ALERT_EMAIL", "").strip()

    placeholders = {"", "email_anda@gmail.com", "email_tujuan_notifikasi@gmail.com", "isi_16_karakter_app_password_gmail"}
    if smtp_user in placeholders or smtp_pass in placeholders or alert_to in placeholders:
        logger.info(
            f"Email alert [{severity}] skipped (SMTP credentials not configured in environment/.env)."
        )
        return False

    msg = EmailMessage()
    msg["Subject"] = f"[PT. MIF Logistics ETL | {severity}] {subject}"
    msg["From"] = smtp_user
    msg["To"] = alert_to
    msg.set_content(body)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        logger.info(f"Email alert [{severity}] sent successfully to {alert_to} via {smtp_host}:{smtp_port}.")
        return True
    except Exception as exc:
        logger.warning(f"Failed to send email alert [{severity}] via SMTP ({smtp_host}:{smtp_port}): {exc}")
        return False


def extract_to_bronze(logger: logging.Logger) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Extract raw CSV datasets and persist immutable snapshots to Bronze Zone."""
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("STAGE 1 (EXTRACT): Reading source CSV files from raw/ directory.")

    files = {
        "logistics": RAW_DIR / "smart_logistics_enriched_dataset.csv",
        "routes": RAW_DIR / "external_indonesia_route_reference.csv",
        "cargo": RAW_DIR / "external_cargo_commodity_reference.csv",
    }

    dfs = {}
    for key, path in files.items():
        if not path.exists():
            logger.critical(f"Missing mandatory source file: {path}")
            raise FileNotFoundError(f"Source file not found: {path}")
        df = pd.read_csv(path)
        bronze_path = BRONZE_DIR / f"{path.stem}.parquet"
        df.to_parquet(bronze_path, index=False)
        dfs[key] = df
        logger.info(f"Extracted {path.name}: {len(df)} rows, {len(df.columns)} columns -> Bronze archived.")

    return dfs["logistics"], dfs["routes"], dfs["cargo"]


def clean_and_enrich(
    df_raw: pd.DataFrame,
    df_routes: pd.DataFrame,
    df_cargo: pd.DataFrame,
    logger: logging.Logger,
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Apply cleansing, validation, standardization, enrichment, and SLA business rules."""
    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("STAGE 2 (TRANSFORM): Applying cleansing, validation, standardization, and SLA rules.")

    metrics = {"raw_rows": len(df_raw)}
    df = df_raw.copy()

    # 1. Cleansing: Whitespace trimming on all object columns
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype("string").str.strip()

    # 2. Standardization: Parse ISO timestamps
    for ts_col in ["Timestamp", "Estimated_Arrival_Time", "Actual_Arrival_Time"]:
        df[ts_col] = pd.to_datetime(df[ts_col], errors="coerce")

    # 3. Validation & Quarantine: Invalid timestamps, bounds, or missing FK references
    valid_assets = set(df_routes["Asset_ID"].str.strip())
    valid_routes = set(df_routes["Corridor_Code"].str.strip())
    valid_cargos = set(df_cargo["Commodity_Code"].str.strip())

    quarantine_mask = (
        df["Timestamp"].isna()
        | df["Estimated_Arrival_Time"].isna()
        | df["Actual_Arrival_Time"].isna()
        | (df["Actual_Arrival_Time"] < df["Timestamp"])
        | (df["Estimated_Arrival_Time"] < df["Timestamp"])
        | (~df["Asset_Utilization"].between(60.0, 100.0))
        | (~df["Waiting_Time"].between(10, 60))
        | (~df["Asset_ID"].isin(valid_assets))
        | (~df["Corridor_Code"].isin(valid_routes))
        | (~df["Commodity_Code"].isin(valid_cargos))
    )

    df_quarantine = df[quarantine_mask].copy()
    metrics["quarantined_rows"] = len(df_quarantine)
    if len(df_quarantine) > 0:
        df_quarantine.to_parquet(QUARANTINE_DIR / "quarantine_records.parquet", index=False)
        logger.warning(f"Quarantined {len(df_quarantine)} invalid records.")
    else:
        logger.info("Boundary & referential validation passed: 0 invalid rows quarantined.")

    df = df[~quarantine_mask].copy()

    # 4. Deduplication on (Asset_ID, Corridor_Code, Timestamp)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["Asset_ID", "Corridor_Code", "Timestamp"], keep="first").copy()
    metrics["duplicates_removed"] = before_dedup - len(df)
    if metrics["duplicates_removed"] > 0:
        logger.warning(f"Removed {metrics['duplicates_removed']} duplicate rows.")
    else:
        logger.info("Deduplication check passed: 0 duplicate records found.")

    # 5. Business Rules & SLA Calculations
    df["Planned_Duration_Hours"] = (
        (df["Estimated_Arrival_Time"] - df["Timestamp"]).dt.total_seconds() / 3600.0
    ).round(2)
    df["Actual_Duration_Hours"] = (
        (df["Actual_Arrival_Time"] - df["Timestamp"]).dt.total_seconds() / 3600.0
    ).round(2)

    raw_delay_min = (df["Actual_Arrival_Time"] - df["Estimated_Arrival_Time"]).dt.total_seconds() / 60.0
    df["Delay_Duration_Minutes"] = raw_delay_min.clip(lower=0.0).round(2)
    df["Is_Delayed_Flag"] = (raw_delay_min > 0).astype(int)
    df["Is_Severe_Dwell_Flag"] = (df["Waiting_Time"] > 45).astype(int)
    df["Is_Detour_Flag"] = (df["Traffic_Status"] == "Detour").astype(int)

    # 6. Null Imputation on Logistics_Delay_Reason
    null_before = int(df["Logistics_Delay_Reason"].isna().sum())
    metrics["null_delay_reason_imputed"] = null_before

    df.loc[df["Logistics_Delay_Reason"].isna() & (df["Is_Delayed_Flag"] == 0), "Logistics_Delay_Reason"] = "None"
    df.loc[df["Logistics_Delay_Reason"].isna() & (df["Is_Delayed_Flag"] == 1), "Logistics_Delay_Reason"] = "Unknown"
    df["Is_Mechanical_Issue_Flag"] = (df["Logistics_Delay_Reason"] == "Mechanical Failure").astype(int)

    if null_before > 0:
        logger.warning(
            f"Imputed {null_before} NULL values in Logistics_Delay_Reason ('None' for On-Time, 'Unknown' for Delayed)."
        )

    # Standardize Shipment_Status display
    df["SLA_Status"] = df["Is_Delayed_Flag"].map({1: "Delayed", 0: "On Time"})

    # 7. Enrich with route and cargo references (avoid duplicate columns)
    cargo_extra_cols = ["Commodity_Code", "Handling_Equipment", "Standard_Dwell_Time_Min", "Mechanical_Risk_Level"]
    df = df.merge(df_cargo[cargo_extra_cols], on="Commodity_Code", how="left")

    metrics["clean_rows"] = len(df)
    silver_path = SILVER_DIR / "staging_delivery_clean.parquet"
    df.to_parquet(silver_path, index=False)
    logger.info(f"Saved cleaned dataset to Silver Zone: {silver_path.name} ({len(df)} rows).")

    return df, metrics


def build_dim_date(df: pd.DataFrame) -> pd.DataFrame:
    """Generate conformed DimDate spanning the full observed calendar range."""
    min_date = df["Timestamp"].dt.normalize().min()
    max_date = max(df["Timestamp"].dt.normalize().max(), df["Actual_Arrival_Time"].dt.normalize().max())
    all_dates = pd.date_range(start=min_date, end=max_date, freq="D")

    dim_date = pd.DataFrame({"Full_Date": all_dates})
    dim_date["Date_SK"] = dim_date["Full_Date"].dt.strftime("%Y%m%d").astype(int)
    dim_date["Day_Of_Week"] = dim_date["Full_Date"].dt.dayofweek + 1  # 1=Mon .. 7=Sun
    dim_date["Day_Name"] = dim_date["Full_Date"].dt.day_name()
    dim_date["Day_Of_Month"] = dim_date["Full_Date"].dt.day
    dim_date["Month_Number"] = dim_date["Full_Date"].dt.month
    dim_date["Month_Name"] = dim_date["Full_Date"].dt.month_name()
    dim_date["Quarter"] = dim_date["Full_Date"].dt.quarter
    dim_date["Year"] = dim_date["Full_Date"].dt.year
    dim_date["Is_Weekend"] = dim_date["Day_Of_Week"].isin([6, 7])
    dim_date["Full_Date"] = dim_date["Full_Date"].dt.date

    cols = [
        "Date_SK", "Full_Date", "Day_Of_Week", "Day_Name",
        "Day_Of_Month", "Month_Number", "Month_Name", "Quarter", "Year", "Is_Weekend"
    ]
    return dim_date[cols]


def build_dim_time() -> pd.DataFrame:
    """Generate static 1,440-row cyclical DimTimeOfDay."""
    rows = []
    for hour in range(24):
        for minute in range(60):
            time_sk = hour * 100 + minute
            if hour < 5:
                bucket = "Dini Hari"
            elif hour < 11:
                bucket = "Pagi"
            elif hour < 15:
                bucket = "Siang"
            elif hour < 18:
                bucket = "Sore"
            else:
                bucket = "Malam"

            if 6 <= hour < 14:
                shift = "Shift 1 Pagi"
            elif 14 <= hour < 22:
                shift = "Shift 2 Siang"
            else:
                shift = "Shift 3 Malam"

            peak = int((7 <= hour < 9) or (16 <= hour < 19 and (hour > 16 or minute >= 30)))
            rows.append({
                "Time_SK": time_sk,
                "Hour_24": hour,
                "Minute": minute,
                "Time_Bucket": bucket,
                "Operational_Shift": shift,
                "Peak_Traffic_Flag": peak,
            })
    return pd.DataFrame(rows)


def build_dim_truck(df_routes: pd.DataFrame, df_clean: pd.DataFrame) -> pd.DataFrame:
    """Build DimTruck (SCD Type 2 structure) with truck specifications."""
    # Map each Asset_ID to its primary commodity to assign realistic fleet class
    primary_cmd = (
        df_clean.groupby("Asset_ID")["Commodity_Code"]
        .agg(lambda s: s.mode().iloc[0])
        .to_dict()
    )

    rows = []
    min_ts = df_clean["Timestamp"].min().date()
    for idx, asset_id in enumerate(sorted(df_routes["Asset_ID"].unique()), start=1):
        cmd = primary_cmd.get(asset_id, "CMD-FMCG-03")
        truck_type, max_payload = TRUCK_SPECS.get(cmd, ("Fuso Box", 14.0))
        rows.append({
            "Truck_SK": idx,
            "Asset_ID": asset_id,
            "Truck_Type": truck_type,
            "Max_Payload_Ton": max_payload,
            "Status_Operational": "Active",
            "Valid_From": min_ts,
            "Valid_To": pd.NaT,
            "Is_Current": True,
        })
    return pd.DataFrame(rows)


def build_dim_route(df_routes: pd.DataFrame, df_clean: pd.DataFrame) -> pd.DataFrame:
    """Build DimRoute (SCD Type 1) enriched with distance and normal planned hours."""
    normal_hours = (
        df_clean.groupby("Corridor_Code")["Planned_Duration_Hours"]
        .median()
        .round(2)
        .to_dict()
    )

    dim_route = df_routes.drop(columns=["Asset_ID"]).drop_duplicates(subset=["Corridor_Code"]).copy()
    dim_route = dim_route.sort_values("Corridor_Code").reset_index(drop=True)
    dim_route.insert(0, "Route_SK", range(1, len(dim_route) + 1))
    dim_route["Standard_Distance_KM"] = dim_route["Corridor_Code"].map(ROUTE_DISTANCE_KM).fillna(250.0)
    dim_route["Normal_Duration_Hours"] = dim_route["Corridor_Code"].map(normal_hours).fillna(5.0)

    cols = [
        "Route_SK", "Corridor_Code", "Origin_City", "Destination_City",
        "Fastest_Route_Name", "Alternative_Route_Name", "Route_Category",
        "Standard_Distance_KM", "Normal_Duration_Hours",
    ]
    return dim_route[cols]


def build_dim_cargo(df_cargo: pd.DataFrame) -> pd.DataFrame:
    """Build DimCargo (SCD Type 1)."""
    dim_cargo = df_cargo.copy().sort_values("Commodity_Code").reset_index(drop=True)
    dim_cargo.insert(0, "Cargo_SK", range(1, len(dim_cargo) + 1))
    cols = [
        "Cargo_SK", "Commodity_Code", "Cargo_Category", "Specific_Commodity",
        "Load_Weight_Class", "Handling_Equipment", "Mechanical_Risk_Level",
        "Standard_Dwell_Time_Min",
    ]
    return dim_cargo[cols]


def _parse_hub_string(raw_label: str) -> Tuple[str, str]:
    """Parse 'City (Hub Name)' into (City, Hub_Name)."""
    match = re.match(r"^(.*?)\s*\((.*?)\)$", raw_label.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return raw_label.strip(), raw_label.strip()


def build_dim_hub(df_routes: pd.DataFrame) -> pd.DataFrame:
    """Build Role-Playing DimHub from all unique origin and destination hub entries."""
    raw_hubs = sorted(
        set(df_routes["Origin_City"].str.strip()).union(set(df_routes["Destination_City"].str.strip()))
    )
    rows = []
    for idx, raw_label in enumerate(raw_hubs, start=1):
        city, hub_name = _parse_hub_string(raw_label)
        province, hub_type, docks = PROVINCE_MAP.get(city, ("Jawa", "Regional Transit Hub", 8))
        city_code = re.sub(r"[^A-Z]", "", city.upper())[:3]
        hub_code = f"HUB-{city_code}-{idx:02d}"
        rows.append({
            "Hub_SK": idx,
            "Hub_Code": hub_code,
            "Hub_Full_Label": raw_label,
            "Hub_Name": hub_name,
            "City": city,
            "Province": province,
            "Hub_Type": hub_type,
            "Loading_Dock_Capacity": docks,
        })
    return pd.DataFrame(rows)


def build_facts_and_validate(
    df_clean: pd.DataFrame,
    dims: Dict[str, pd.DataFrame],
    logger: logging.Logger,
) -> Dict[str, int]:
    """Assemble 3 Core Fact Tables, persist 9-table Star Schema to Gold Zone, and reconcile."""
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("STAGE 3 (LOAD TO GOLD): Constructing 9-Table Kimball Multi-Fact Star Schema.")

    # Save 6 Dimensions
    for dim_name, dim_df in dims.items():
        dim_df.to_parquet(GOLD_DIR / f"{dim_name}.parquet", index=False)
        logger.info(f"Saved dimension {dim_name}.parquet: {len(dim_df)} rows.")

    # Build Surrogate Key Lookup Dictionaries
    truck_map = dims["DimTruck"].set_index("Asset_ID")["Truck_SK"].to_dict()
    route_map = dims["DimRoute"].set_index("Corridor_Code")["Route_SK"].to_dict()
    cargo_map = dims["DimCargo"].set_index("Commodity_Code")["Cargo_SK"].to_dict()
    hub_map = dims["DimHub"].set_index("Hub_Full_Label")["Hub_SK"].to_dict()

    df = df_clean.copy().reset_index(drop=True)
    df["Date_SK"] = df["Timestamp"].dt.strftime("%Y%m%d").astype(int)
    df["Time_SK"] = df["Timestamp"].dt.hour * 100 + df["Timestamp"].dt.minute
    df["Truck_SK"] = df["Asset_ID"].map(truck_map)
    df["Route_SK"] = df["Corridor_Code"].map(route_map)
    df["Cargo_SK"] = df["Commodity_Code"].map(cargo_map)
    df["Origin_Hub_SK"] = df["Origin_City"].map(hub_map)
    df["Destination_Hub_SK"] = df["Destination_City"].map(hub_map)

    # Assert 100% Referential Integrity across all FK columns
    fk_cols = ["Date_SK", "Time_SK", "Truck_SK", "Route_SK", "Cargo_SK", "Origin_Hub_SK", "Destination_Hub_SK"]
    null_fks = df[fk_cols].isna().sum()
    if (null_fks > 0).any():
        logger.critical(f"Referential integrity failure! Null FKs detected: {null_fks.to_dict()}")
        raise ValueError("Referential integrity violation during fact table mapping.")

    # 1. FactShipmentDelivery
    fact_shipment = pd.DataFrame({
        "Shipment_Fact_ID": range(1, len(df) + 1),
        "Date_SK": df["Date_SK"],
        "Time_SK": df["Time_SK"],
        "Truck_SK": df["Truck_SK"].astype(int),
        "Route_SK": df["Route_SK"].astype(int),
        "Cargo_SK": df["Cargo_SK"].astype(int),
        "Origin_Hub_SK": df["Origin_Hub_SK"].astype(int),
        "Destination_Hub_SK": df["Destination_Hub_SK"].astype(int),
        "Departure_Timestamp": df["Timestamp"],
        "Estimated_Arrival_Time": df["Estimated_Arrival_Time"],
        "Actual_Arrival_Time": df["Actual_Arrival_Time"],
        "Shipment_Status": df["Shipment_Status"],
        "SLA_Status": df["SLA_Status"],
        "Logistics_Delay_Reason": df["Logistics_Delay_Reason"],
        "Planned_Duration_Hours": df["Planned_Duration_Hours"],
        "Actual_Duration_Hours": df["Actual_Duration_Hours"],
        "Delay_Duration_Minutes": df["Delay_Duration_Minutes"],
        "Is_Delayed_Flag": df["Is_Delayed_Flag"],
        "Delivery_Count": 1,
    })

    # 2. FactHubDwellTime (hub dwell occurs at Origin Hub check-in/loading)
    fact_dwell = pd.DataFrame({
        "Dwell_Fact_ID": range(1, len(df) + 1),
        "Date_SK": df["Date_SK"],
        "Time_SK": df["Time_SK"],
        "Truck_SK": df["Truck_SK"].astype(int),
        "Route_SK": df["Route_SK"].astype(int),
        "Cargo_SK": df["Cargo_SK"].astype(int),
        "Hub_SK": df["Origin_Hub_SK"].astype(int),
        "Waiting_Time_Minutes": df["Waiting_Time"].astype(int),
        "Is_Severe_Dwell_Flag": df["Is_Severe_Dwell_Flag"],
        "Hub_Dwell_Event_Count": 1,
    })

    # 3. FactFleetUtilization
    fact_fleet = pd.DataFrame({
        "Fleet_Fact_ID": range(1, len(df) + 1),
        "Date_SK": df["Date_SK"],
        "Time_SK": df["Time_SK"],
        "Truck_SK": df["Truck_SK"].astype(int),
        "Route_SK": df["Route_SK"].astype(int),
        "Cargo_SK": df["Cargo_SK"].astype(int),
        "Traffic_Status": df["Traffic_Status"],
        "Asset_Utilization_Percentage": df["Asset_Utilization"].astype(float),
        "Is_Detour_Flag": df["Is_Detour_Flag"],
        "Is_Mechanical_Issue_Flag": df["Is_Mechanical_Issue_Flag"],
        "Fleet_Trip_Count": 1,
    })

    facts = {
        "FactShipmentDelivery": fact_shipment,
        "FactHubDwellTime": fact_dwell,
        "FactFleetUtilization": fact_fleet,
    }

    row_counts = {name: len(tbl) for name, tbl in dims.items()}
    for fact_name, fact_df in facts.items():
        fact_df.to_parquet(GOLD_DIR / f"{fact_name}.parquet", index=False)
        row_counts[fact_name] = len(fact_df)
        logger.info(f"Saved fact table {fact_name}.parquet: {len(fact_df)} rows.")

    return row_counts, facts


def load_to_postgresql(
    dims: Dict[str, pd.DataFrame],
    facts: Dict[str, pd.DataFrame],
    dq_metrics: Dict[str, int],
    start_time: datetime,
    duration_sec: float,
    reconciliation_passed: bool,
    logger: logging.Logger,
    retry_delays: Optional[List[int]] = None,
    db_url_override: Optional[str] = None,
) -> Tuple[bool, int, Optional[str]]:
    """
    Load the 9-table Kimball Star Schema + Audit Log into PostgreSQL 16 atomically
    with multi-attempt exponential backoff retry (default: 5s, 15s, 45s).
    """
    delays = retry_delays if retry_delays is not None else [5, 15, 45]
    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        msg = "SQLAlchemy not installed; skipping PostgreSQL load (Parquet Gold still saved)."
        logger.warning(msg)
        return False, 0, msg

    db_url = db_url_override or os.getenv(
        "DWH_DB_URL",
        "postgresql+psycopg2://mif_admin:mif_secret_2026@localhost:5432/mif_logistics_dwh",
    )
    sql_init_path = BASE_DIR / "sql" / "init_dwh_schema.sql"
    max_attempts = len(delays) + 1
    last_error: Optional[str] = None

    logger.info(
        f"STAGE 4 (LOAD TO POSTGRESQL 16): Atomic load enabled with exponential backoff retries {delays}s."
    )

    for attempt in range(1, max_attempts + 1):
        try:
            engine = create_engine(db_url, connect_args={"connect_timeout": 3})
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            with engine.begin() as conn:
                # Ensure schema tables, PKs, FKs, B-Tree indexes, and view exist
                if sql_init_path.exists():
                    raw_sql = sql_init_path.read_text(encoding="utf-8")
                    conn.exec_driver_sql(raw_sql)

                # Load 6 Conformed Dimensions first (respecting FK dependency order)
                dim_order = ["DimDate", "DimTimeOfDay", "DimTruck", "DimRoute", "DimCargo", "DimHub"]
                for dim_name in dim_order:
                    dim_df = dims[dim_name].copy()
                    dim_df.to_sql(
                        dim_name, con=conn, if_exists="append", index=False, method="multi", chunksize=500
                    )
                    logger.info(f"PostgreSQL loaded dimension {dim_name}: {len(dim_df)} rows.")

                # Load 3 Core Fact Tables
                fact_order = ["FactShipmentDelivery", "FactHubDwellTime", "FactFleetUtilization"]
                for fact_name in fact_order:
                    fact_df = facts[fact_name].copy()
                    fact_df.to_sql(
                        fact_name, con=conn, if_exists="append", index=False, method="multi", chunksize=500
                    )
                    logger.info(f"PostgreSQL loaded fact {fact_name}: {len(fact_df)} rows.")

                # Record ETL Audit Log in PostgreSQL
                conn.execute(
                    text(
                        """
                        INSERT INTO etl_execution_audit_log (
                            execution_timestamp, duration_seconds, status,
                            raw_rows, clean_rows, quarantined_rows,
                            duplicates_removed, null_imputed, reconciliation_passed
                        ) VALUES (
                            :ts, :dur, :st, :raw, :clean, :quar, :dups, :nulls, :recon
                        )
                        """
                    ),
                    {
                        "ts": start_time,
                        "dur": duration_sec,
                        "st": "SUCCESS",
                        "raw": dq_metrics["raw_rows"],
                        "clean": dq_metrics["clean_rows"],
                        "quar": dq_metrics["quarantined_rows"],
                        "dups": dq_metrics["duplicates_removed"],
                        "nulls": dq_metrics["null_delay_reason_imputed"],
                        "recon": reconciliation_passed,
                    },
                )
                logger.info("PostgreSQL atomic transaction committed successfully (9 tables + audit log).")
            return True, attempt - 1, None
        except Exception as exc:
            last_error = str(exc).splitlines()[0]
            if attempt < max_attempts:
                wait_sec = delays[attempt - 1]
                logger.warning(
                    f"PostgreSQL load attempt {attempt}/{max_attempts} failed ({last_error}). "
                    f"Retrying in {wait_sec}s (exponential backoff retry {attempt}/{len(delays)})..."
                )
                time.sleep(wait_sec)
            else:
                logger.error(
                    f"PostgreSQL load failed permanently after {len(delays)} exponential backoff retries "
                    f"({delays}s): {last_error} | Transaction rolled back safely; Gold Parquet remains active."
                )

    return False, len(delays), last_error


def parse_cli_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="PT. MIF Logistics Medallion ETL Pipeline with Exponential Backoff & Gmail Alerts"
    )
    parser.add_argument(
        "--retry-delays",
        type=str,
        default=None,
        help="Override comma-separated exponential backoff delays in seconds (e.g. '1,2,3' for fast test).",
    )
    parser.add_argument(
        "--notify-success",
        action="store_true",
        help="Send an email summary via Gmail SMTP even when ETL completes with SUCCESS.",
    )
    parser.add_argument(
        "--simulate-pg-error",
        action="store_true",
        help="Simulate an unreachable PostgreSQL port to verify exponential backoff retries and ERROR alert.",
    )
    return parser.parse_args()


def main() -> None:
    load_local_env(BASE_DIR / ".env")
    args = parse_cli_args()

    retry_delays = parse_retry_delays(args.retry_delays or os.getenv("ETL_RETRY_DELAYS"))
    notify_on_success = args.notify_success or (
        os.getenv("ETL_NOTIFY_ON_SUCCESS", "false").strip().lower() in {"1", "true", "yes"}
    )
    db_url_override = (
        "postgresql+psycopg2://mif_admin:mif_secret_2026@127.0.0.1:5499/mif_logistics_dwh"
        if args.simulate_pg_error
        else None
    )

    start_time = datetime.now()
    logger = setup_logger(LOG_DIR / "etl_pipeline.log")
    logger.info("=== STARTING PT. MIF LOGISTICS MEDALLION ETL PIPELINE ===")
    if args.simulate_pg_error:
        logger.warning("SIMULATION MODE ACTIVE: Targeting unreachable PostgreSQL port 5499 to test retry & alert.")

    email_alert_sent = False
    try:
        df_raw, df_routes, df_cargo = extract_to_bronze(logger)
        df_clean, dq_metrics = clean_and_enrich(df_raw, df_routes, df_cargo, logger)

        dims = {
            "DimDate": build_dim_date(df_clean),
            "DimTimeOfDay": build_dim_time(),
            "DimTruck": build_dim_truck(df_routes, df_clean),
            "DimRoute": build_dim_route(df_routes, df_clean),
            "DimCargo": build_dim_cargo(df_cargo),
            "DimHub": build_dim_hub(df_routes),
        }

        table_counts, facts = build_facts_and_validate(df_clean, dims, logger)

        reconciliation_passed = (
            dq_metrics["raw_rows"] - dq_metrics["quarantined_rows"] - dq_metrics["duplicates_removed"]
            == table_counts["FactShipmentDelivery"]
            == table_counts["FactHubDwellTime"]
            == table_counts["FactFleetUtilization"]
        )
        duration_sec = round((datetime.now() - start_time).total_seconds(), 3)

        pg_loaded, retry_used, pg_error = load_to_postgresql(
            dims,
            facts,
            dq_metrics,
            start_time,
            duration_sec,
            reconciliation_passed,
            logger,
            retry_delays=retry_delays,
            db_url_override=db_url_override,
        )
        total_duration_sec = round((datetime.now() - start_time).total_seconds(), 3)
        overall_status = "SUCCESS" if pg_loaded else "PARTIAL_SUCCESS_PARQUET_ONLY"

        # Automated Email Alerting Rules (Subbab 2.8 Tabel 6)
        if not pg_loaded:
            body = (
                f"Peringatan ERROR pada Pipeline ETL PT. MIF Logistics\n"
                f"Waktu Eksekusi      : {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Status Akhir        : {overall_status}\n"
                f"Percobaan Ulang     : {retry_used} kali (jeda {retry_delays} detik)\n"
                f"Detail Galat        : {pg_error}\n"
                f"Rekonsiliasi Gold   : {reconciliation_passed} ({dq_metrics['clean_rows']} baris bersih)\n"
                f"Tindakan Otomatis   : Transaksi PostgreSQL dibatalkan (rollback); lapisan Gold Parquet tetap aman.\n"
                f"Rekomendasi         : Periksa layanan kontainer mif_logistics_postgres lalu jalankan ulang etl/run_etl.py.\n"
            )
            email_alert_sent = send_email_alert(
                "Gagal Memuat PostgreSQL 16 Setelah Retry Exponential Backoff",
                body,
                "ERROR",
                logger,
            )
        elif dq_metrics["quarantined_rows"] > 0:
            body = (
                f"Peringatan WARNING Karantina Data pada Pipeline ETL PT. MIF Logistics\n"
                f"Waktu Eksekusi      : {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Baris Dikarantina   : {dq_metrics['quarantined_rows']} baris (data/lake/quarantine/)\n"
                f"Baris Bersih Dimuat : {dq_metrics['clean_rows']} baris\n"
                f"Status PostgreSQL   : Loaded = {pg_loaded}\n"
            )
            email_alert_sent = send_email_alert(
                f"Terdeteksi {dq_metrics['quarantined_rows']} Baris Karantina pada ETL",
                body,
                "WARNING",
                logger,
            )
        elif notify_on_success:
            body = (
                f"Ringkasan Eksekusi Pipeline ETL PT. MIF Logistics (BERHASIL)\n"
                f"Waktu Eksekusi      : {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Durasi Total        : {total_duration_sec} detik\n"
                f"Status Akhir        : SUCCESS\n"
                f"Data Masuk / Bersih : {dq_metrics['raw_rows']} / {dq_metrics['clean_rows']} baris\n"
                f"Karantina / Duplikat: {dq_metrics['quarantined_rows']} / {dq_metrics['duplicates_removed']} baris\n"
                f"Imputasi NULL       : {dq_metrics['null_delay_reason_imputed']} baris\n"
                f"PostgreSQL 16 DWH   : Loaded = {pg_loaded} (9 Tabel Star Schema + 8 Indeks B-Tree)\n"
                f"Rekonsiliasi Baris  : {reconciliation_passed}\n"
            )
            email_alert_sent = send_email_alert(
                "Eksekusi Pipeline ETL Harian Selesai (SUCCESS)",
                body,
                "INFO",
                logger,
            )

        audit_summary = {
            "execution_timestamp": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_seconds": total_duration_sec,
            "status": overall_status,
            "postgres_loaded": pg_loaded,
            "retry_attempts_used": retry_used,
            "email_alert_sent": email_alert_sent,
            "data_quality_metrics": dq_metrics,
            "gold_star_schema_row_counts": table_counts,
            "reconciliation_passed": reconciliation_passed,
        }

        audit_path = GOLD_DIR / "etl_execution_audit_log.json"
        with open(audit_path, "w", encoding="utf-8") as f:
            json.dump(audit_summary, f, indent=2)

        logger.info(f"Row Count Reconciliation Passed: {audit_summary['reconciliation_passed']}")
        logger.info(f"PostgreSQL 16 DWH Loaded: {pg_loaded} (retries used: {retry_used})")
        logger.info(f"Email Alert Sent: {email_alert_sent}")
        logger.info(f"Audit summary written to: {audit_path}")
        logger.info(f"=== ETL PIPELINE COMPLETED IN {total_duration_sec} SECONDS ===")
    except Exception as exc:
        logger.critical(f"CRITICAL ETL pipeline failure: {exc}")
        body = (
            f"Peringatan CRITICAL: Pipeline ETL PT. MIF Logistics Berhenti!\n"
            f"Waktu Kejadian : {start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Detail Galat   : {exc}\n"
            f"Berkas Log     : logs/etl_pipeline.log\n"
        )
        send_email_alert("Kegagalan Fatal (CRITICAL) Pipeline ETL", body, "CRITICAL", logger)
        raise


if __name__ == "__main__":
    main()
