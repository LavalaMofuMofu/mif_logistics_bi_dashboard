-- ============================================================================
-- Validation & Reconciliation Queries for PT. MIF Logistics PostgreSQL 16 DWH
-- ============================================================================

-- 1. Row Count Verification across all 9 Star Schema Tables
SELECT table_name, row_count FROM (
    SELECT 'DimDate' AS table_name, COUNT(*) AS row_count FROM "DimDate"
    UNION ALL SELECT 'DimTimeOfDay', COUNT(*) FROM "DimTimeOfDay"
    UNION ALL SELECT 'DimTruck', COUNT(*) FROM "DimTruck"
    UNION ALL SELECT 'DimRoute', COUNT(*) FROM "DimRoute"
    UNION ALL SELECT 'DimCargo', COUNT(*) FROM "DimCargo"
    UNION ALL SELECT 'DimHub', COUNT(*) FROM "DimHub"
    UNION ALL SELECT 'FactShipmentDelivery', COUNT(*) FROM "FactShipmentDelivery"
    UNION ALL SELECT 'FactHubDwellTime', COUNT(*) FROM "FactHubDwellTime"
    UNION ALL SELECT 'FactFleetUtilization', COUNT(*) FROM "FactFleetUtilization"
) t;

-- 2. KPI Reconciliation Query (Matches Streamlit Dashboard Modules 1 to 4)
SELECT
    COUNT(*) AS total_pengiriman,
    ROUND((1.0 - AVG("Is_Delayed_Flag")) * 100.0, 1) AS otdr_persen,
    SUM("Is_Delayed_Flag") AS total_terlambat,
    ROUND(AVG(CASE WHEN "Is_Delayed_Flag" = 1 THEN "Delay_Duration_Minutes" END), 1) AS rata_terlambat_menit,
    ROUND(AVG("Waiting_Time_Minutes"), 1) AS rata_tunggu_hub_menit,
    SUM("Is_Severe_Dwell_Flag") AS antrean_kritis_45m,
    ROUND(AVG("Asset_Utilization_Percentage"), 1) AS rata_utilisasi_persen,
    SUM("Is_Mechanical_Issue_Flag") AS insiden_mekanis,
    ROUND((1.0 - AVG("Is_Mechanical_Issue_Flag")) * 100.0, 1) AS kesiapan_armada_persen
FROM vw_logistics_analytical_mart;

-- 3. B-Tree Indexes Verification
SELECT tablename, indexname
FROM pg_indexes
WHERE schemaname = 'public' AND indexname LIKE 'idx_%'
ORDER BY tablename, indexname;

-- 4. Latest ETL Audit Trail Entry
SELECT * FROM etl_execution_audit_log ORDER BY audit_id DESC LIMIT 1;
