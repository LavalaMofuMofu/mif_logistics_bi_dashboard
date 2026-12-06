-- ============================================================================
-- PT. MIF Logistics Data Warehouse — Kimball 9-Table Multi-Fact Star Schema
-- Target DBMS: PostgreSQL 16
-- 6 Conformed Dimensions + 3 Core Fact Tables + Audit Log + B-Tree Indexes
-- ============================================================================

DROP VIEW IF EXISTS vw_logistics_analytical_mart CASCADE;
DROP TABLE IF EXISTS "FactShipmentDelivery" CASCADE;
DROP TABLE IF EXISTS "FactHubDwellTime" CASCADE;
DROP TABLE IF EXISTS "FactFleetUtilization" CASCADE;
DROP TABLE IF EXISTS "DimHub" CASCADE;
DROP TABLE IF EXISTS "DimCargo" CASCADE;
DROP TABLE IF EXISTS "DimRoute" CASCADE;
DROP TABLE IF EXISTS "DimTruck" CASCADE;
DROP TABLE IF EXISTS "DimTimeOfDay" CASCADE;
DROP TABLE IF EXISTS "DimDate" CASCADE;
DROP TABLE IF EXISTS etl_execution_audit_log CASCADE;

-- 1. Conformed Dimension: DimDate
CREATE TABLE "DimDate" (
    "Date_SK"       INTEGER PRIMARY KEY,
    "Full_Date"     DATE NOT NULL,
    "Day_Of_Week"   INTEGER NOT NULL,
    "Day_Name"      VARCHAR(20) NOT NULL,
    "Day_Of_Month"  INTEGER NOT NULL,
    "Month_Number"  INTEGER NOT NULL,
    "Month_Name"    VARCHAR(20) NOT NULL,
    "Quarter"       INTEGER NOT NULL,
    "Year"          INTEGER NOT NULL,
    "Is_Weekend"    BOOLEAN NOT NULL
);

-- 2. Conformed Dimension: DimTimeOfDay (1,440 cyclical minutes)
CREATE TABLE "DimTimeOfDay" (
    "Time_SK"           INTEGER PRIMARY KEY,
    "Hour_24"           INTEGER NOT NULL,
    "Minute"            INTEGER NOT NULL,
    "Time_Bucket"       VARCHAR(30) NOT NULL,
    "Operational_Shift" VARCHAR(30) NOT NULL,
    "Peak_Traffic_Flag" INTEGER NOT NULL
);

-- 3. Conformed Dimension: DimTruck (SCD Type 2)
CREATE TABLE "DimTruck" (
    "Truck_SK"           INTEGER PRIMARY KEY,
    "Asset_ID"           VARCHAR(20) NOT NULL,
    "Truck_Type"         VARCHAR(50) NOT NULL,
    "Max_Payload_Ton"    NUMERIC(5, 2) NOT NULL,
    "Status_Operational" VARCHAR(30) NOT NULL,
    "Valid_From"         DATE NOT NULL,
    "Valid_To"           DATE NULL,
    "Is_Current"         BOOLEAN NOT NULL
);

-- 4. Conformed Dimension: DimRoute (SCD Type 1)
CREATE TABLE "DimRoute" (
    "Route_SK"               INTEGER PRIMARY KEY,
    "Corridor_Code"          VARCHAR(30) NOT NULL UNIQUE,
    "Origin_City"            VARCHAR(100) NOT NULL,
    "Destination_City"       VARCHAR(100) NOT NULL,
    "Fastest_Route_Name"     VARCHAR(150) NOT NULL,
    "Alternative_Route_Name" VARCHAR(150) NOT NULL,
    "Route_Category"         VARCHAR(60) NOT NULL,
    "Standard_Distance_KM"   NUMERIC(8, 2) NOT NULL,
    "Normal_Duration_Hours"  NUMERIC(5, 2) NOT NULL
);

-- 5. Conformed Dimension: DimCargo (SCD Type 1)
CREATE TABLE "DimCargo" (
    "Cargo_SK"                INTEGER PRIMARY KEY,
    "Commodity_Code"          VARCHAR(30) NOT NULL UNIQUE,
    "Cargo_Category"          VARCHAR(100) NOT NULL,
    "Specific_Commodity"      VARCHAR(150) NOT NULL,
    "Load_Weight_Class"       VARCHAR(50) NOT NULL,
    "Handling_Equipment"      VARCHAR(100) NOT NULL,
    "Mechanical_Risk_Level"   VARCHAR(20) NOT NULL,
    "Standard_Dwell_Time_Min" VARCHAR(30) NOT NULL
);

-- 6. Conformed Dimension: DimHub (Role-Playing Dimension)
CREATE TABLE "DimHub" (
    "Hub_SK"                INTEGER PRIMARY KEY,
    "Hub_Code"              VARCHAR(30) NOT NULL UNIQUE,
    "Hub_Full_Label"        VARCHAR(150) NOT NULL,
    "Hub_Name"              VARCHAR(150) NOT NULL,
    "City"                  VARCHAR(100) NOT NULL,
    "Province"              VARCHAR(100) NOT NULL,
    "Hub_Type"              VARCHAR(50) NOT NULL,
    "Loading_Dock_Capacity" INTEGER NOT NULL
);

-- 7. Core Fact Table 1: FactShipmentDelivery
CREATE TABLE "FactShipmentDelivery" (
    "Shipment_Fact_ID"        BIGINT PRIMARY KEY,
    "Date_SK"                 INTEGER NOT NULL REFERENCES "DimDate"("Date_SK"),
    "Time_SK"                 INTEGER NOT NULL REFERENCES "DimTimeOfDay"("Time_SK"),
    "Truck_SK"                INTEGER NOT NULL REFERENCES "DimTruck"("Truck_SK"),
    "Route_SK"                INTEGER NOT NULL REFERENCES "DimRoute"("Route_SK"),
    "Cargo_SK"                INTEGER NOT NULL REFERENCES "DimCargo"("Cargo_SK"),
    "Origin_Hub_SK"           INTEGER NOT NULL REFERENCES "DimHub"("Hub_SK"),
    "Destination_Hub_SK"      INTEGER NOT NULL REFERENCES "DimHub"("Hub_SK"),
    "Departure_Timestamp"     TIMESTAMP NOT NULL,
    "Estimated_Arrival_Time"  TIMESTAMP NOT NULL,
    "Actual_Arrival_Time"     TIMESTAMP NOT NULL,
    "Shipment_Status"         VARCHAR(30) NOT NULL,
    "SLA_Status"              VARCHAR(20) NOT NULL,
    "Logistics_Delay_Reason"  VARCHAR(50) NOT NULL,
    "Planned_Duration_Hours"  NUMERIC(6, 2) NOT NULL,
    "Actual_Duration_Hours"   NUMERIC(6, 2) NOT NULL,
    "Delay_Duration_Minutes"  NUMERIC(8, 2) NOT NULL,
    "Is_Delayed_Flag"         INTEGER NOT NULL,
    "Delivery_Count"          INTEGER NOT NULL DEFAULT 1
);

-- 8. Core Fact Table 2: FactHubDwellTime
CREATE TABLE "FactHubDwellTime" (
    "Dwell_Fact_ID"         BIGINT PRIMARY KEY,
    "Date_SK"               INTEGER NOT NULL REFERENCES "DimDate"("Date_SK"),
    "Time_SK"               INTEGER NOT NULL REFERENCES "DimTimeOfDay"("Time_SK"),
    "Truck_SK"              INTEGER NOT NULL REFERENCES "DimTruck"("Truck_SK"),
    "Route_SK"              INTEGER NOT NULL REFERENCES "DimRoute"("Route_SK"),
    "Cargo_SK"              INTEGER NOT NULL REFERENCES "DimCargo"("Cargo_SK"),
    "Hub_SK"                INTEGER NOT NULL REFERENCES "DimHub"("Hub_SK"),
    "Waiting_Time_Minutes"  INTEGER NOT NULL,
    "Is_Severe_Dwell_Flag"  INTEGER NOT NULL,
    "Hub_Dwell_Event_Count" INTEGER NOT NULL DEFAULT 1
);

-- 9. Core Fact Table 3: FactFleetUtilization
CREATE TABLE "FactFleetUtilization" (
    "Fleet_Fact_ID"                BIGINT PRIMARY KEY,
    "Date_SK"                      INTEGER NOT NULL REFERENCES "DimDate"("Date_SK"),
    "Time_SK"                      INTEGER NOT NULL REFERENCES "DimTimeOfDay"("Time_SK"),
    "Truck_SK"                     INTEGER NOT NULL REFERENCES "DimTruck"("Truck_SK"),
    "Route_SK"                     INTEGER NOT NULL REFERENCES "DimRoute"("Route_SK"),
    "Cargo_SK"                     INTEGER NOT NULL REFERENCES "DimCargo"("Cargo_SK"),
    "Traffic_Status"               VARCHAR(30) NOT NULL,
    "Asset_Utilization_Percentage" NUMERIC(5, 2) NOT NULL,
    "Is_Detour_Flag"               INTEGER NOT NULL,
    "Is_Mechanical_Issue_Flag"     INTEGER NOT NULL,
    "Fleet_Trip_Count"             INTEGER NOT NULL DEFAULT 1
);

-- 10. ETL Execution Audit Log
CREATE TABLE etl_execution_audit_log (
    audit_id                SERIAL PRIMARY KEY,
    execution_timestamp     TIMESTAMP NOT NULL,
    duration_seconds        NUMERIC(8, 3) NOT NULL,
    status                  VARCHAR(20) NOT NULL,
    raw_rows                INTEGER NOT NULL,
    clean_rows              INTEGER NOT NULL,
    quarantined_rows        INTEGER NOT NULL,
    duplicates_removed      INTEGER NOT NULL,
    null_imputed            INTEGER NOT NULL,
    reconciliation_passed   BOOLEAN NOT NULL
);

-- B-Tree Indexes on Foreign Keys & Composite Analytical Keys
CREATE INDEX idx_fact_ship_date_route ON "FactShipmentDelivery" ("Date_SK", "Route_SK");
CREATE INDEX idx_fact_ship_truck      ON "FactShipmentDelivery" ("Truck_SK");
CREATE INDEX idx_fact_ship_cargo      ON "FactShipmentDelivery" ("Cargo_SK");
CREATE INDEX idx_fact_ship_orig_hub   ON "FactShipmentDelivery" ("Origin_Hub_SK");
CREATE INDEX idx_fact_dwell_date_hub  ON "FactHubDwellTime" ("Date_SK", "Hub_SK");
CREATE INDEX idx_fact_dwell_time      ON "FactHubDwellTime" ("Time_SK");
CREATE INDEX idx_fact_fleet_date_trk  ON "FactFleetUtilization" ("Date_SK", "Truck_SK");
CREATE INDEX idx_fact_fleet_route     ON "FactFleetUtilization" ("Route_SK");

-- Unified Analytical Data Mart View
CREATE VIEW vw_logistics_analytical_mart AS
SELECT
    fs."Shipment_Fact_ID",
    fs."Date_SK",
    fs."Time_SK",
    fs."Truck_SK",
    fs."Route_SK",
    fs."Cargo_SK",
    fs."Origin_Hub_SK",
    fs."Destination_Hub_SK",
    fs."Departure_Timestamp",
    fs."Estimated_Arrival_Time",
    fs."Actual_Arrival_Time",
    fs."Shipment_Status",
    fs."SLA_Status",
    fs."Logistics_Delay_Reason",
    fs."Planned_Duration_Hours",
    fs."Actual_Duration_Hours",
    fs."Delay_Duration_Minutes",
    fs."Is_Delayed_Flag",
    fs."Delivery_Count",
    dd."Full_Date",
    dd."Day_Of_Week",
    dd."Day_Name",
    dd."Day_Of_Month",
    dd."Month_Number",
    dd."Month_Name",
    dd."Quarter",
    dd."Year",
    dd."Is_Weekend",
    dt."Hour_24",
    dt."Minute",
    dt."Time_Bucket",
    dt."Operational_Shift",
    dt."Peak_Traffic_Flag",
    tr."Asset_ID",
    tr."Truck_Type",
    tr."Max_Payload_Ton",
    rt."Corridor_Code",
    rt."Origin_City",
    rt."Destination_City",
    rt."Route_Category",
    rt."Standard_Distance_KM",
    cg."Commodity_Code",
    cg."Cargo_Category",
    cg."Load_Weight_Class",
    cg."Mechanical_Risk_Level",
    fd."Hub_SK",
    fd."Waiting_Time_Minutes",
    fd."Is_Severe_Dwell_Flag",
    hb."Hub_Name",
    hb."City",
    hb."Province",
    hb."Hub_Type",
    ff."Traffic_Status",
    ff."Asset_Utilization_Percentage",
    ff."Is_Detour_Flag",
    ff."Is_Mechanical_Issue_Flag"
FROM "FactShipmentDelivery" fs
JOIN "DimDate" dd ON fs."Date_SK" = dd."Date_SK"
JOIN "DimTimeOfDay" dt ON fs."Time_SK" = dt."Time_SK"
JOIN "DimTruck" tr ON fs."Truck_SK" = tr."Truck_SK"
JOIN "DimRoute" rt ON fs."Route_SK" = rt."Route_SK"
JOIN "DimCargo" cg ON fs."Cargo_SK" = cg."Cargo_SK"
JOIN "FactHubDwellTime" fd ON fs."Shipment_Fact_ID" = fd."Dwell_Fact_ID"
JOIN "DimHub" hb ON fd."Hub_SK" = hb."Hub_SK"
JOIN "FactFleetUtilization" ff ON fs."Shipment_Fact_ID" = ff."Fleet_Fact_ID";
