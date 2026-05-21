-- ============================================================
-- Mississippi Health Vulnerability Analysis — Schema
-- Gulf South Center Hack-a-thon 2026, Round 1
-- Author: Mustaqim Nishat
-- Datasets: CDC PLACES 2024, CDC SVI 2022, HRSA HPSA 2024
-- ============================================================

-- Master county reference (82 Mississippi counties)
CREATE TABLE IF NOT EXISTS counties (
    fips        TEXT PRIMARY KEY,       -- 5-digit FIPS code (e.g., "28001")
    county_name TEXT NOT NULL,
    state       TEXT NOT NULL DEFAULT 'MS'
);

-- CDC PLACES: age-adjusted health outcome prevalence by county and measure
CREATE TABLE IF NOT EXISTS places_health (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fips            TEXT    NOT NULL,
    measure_id      TEXT    NOT NULL,   -- e.g., DIABETES, OBESITY, BPHIGH
    measure         TEXT    NOT NULL,
    category        TEXT,
    data_value      REAL,               -- age-adjusted prevalence (%)
    low_ci          REAL,               -- 95% CI lower bound
    high_ci         REAL,               -- 95% CI upper bound
    total_pop       INTEGER,
    year            INTEGER,
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- CDC SVI 2022: social vulnerability indices aggregated to county level
-- Source: census-tract-level data aggregated by county FIPS (first 5 digits)
CREATE TABLE IF NOT EXISTS svi (
    fips            TEXT PRIMARY KEY,
    county_name     TEXT,
    total_pop       INTEGER,
    -- RPL = ranked percentile (0=least vulnerable, 1=most vulnerable)
    rpl_themes      REAL,   -- overall composite vulnerability
    rpl_theme1      REAL,   -- socioeconomic status
    rpl_theme2      REAL,   -- household composition & disability
    rpl_theme3      REAL,   -- minority status & language
    rpl_theme4      REAL,   -- housing type & transportation
    -- Raw indicators (%)
    ep_pov150       REAL,   -- below 150% poverty line
    ep_unemp        REAL,   -- unemployed
    ep_nohsdp       REAL,   -- no high school diploma
    ep_uninsur      REAL,   -- uninsured
    ep_age65        REAL,   -- age 65+
    ep_disabl       REAL,   -- with disability
    ep_minrty       REAL,   -- minority population
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- K-Means cluster assignments (k=4) — added by src/06_clustering.py
CREATE TABLE IF NOT EXISTS county_clusters (
    fips    TEXT PRIMARY KEY,
    cluster TEXT NOT NULL,          -- Critical Need / High Burden / Moderate Burden / Lower Burden
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- HRSA HPSA shortage designations aggregated to county level — added by src/07b_load_hrsa.py
CREATE TABLE IF NOT EXISTS shortage_areas (
    fips                     TEXT PRIMARY KEY,
    pc_hpsa_count            REAL,   -- count of active primary care HPSA designations
    pc_avg_score             REAL,   -- avg HPSA score (0-25, higher = more severe)
    pc_max_score             REAL,   -- max HPSA score in county
    pc_fte                   REAL,   -- total FTE shortage
    composite_shortage_score REAL,   -- mean of max scores across disciplines
    shortage_tier            TEXT,   -- No Designated Shortage / Low / Moderate / Severe
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- Derived view: unified county health + vulnerability profile
CREATE VIEW IF NOT EXISTS county_burden AS
WITH disease_burden AS (
    SELECT
        fips,
        AVG(CASE WHEN measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
                 THEN data_value END)                                    AS chronic_disease_avg,
        MAX(CASE WHEN measure_id = 'DIABETES'  THEN data_value END)     AS diabetes_pct,
        MAX(CASE WHEN measure_id = 'OBESITY'   THEN data_value END)     AS obesity_pct,
        MAX(CASE WHEN measure_id = 'BPHIGH'    THEN data_value END)     AS hypertension_pct,
        MAX(CASE WHEN measure_id = 'MHLTH'     THEN data_value END)     AS mental_health_pct,
        MAX(CASE WHEN measure_id = 'CSMOKING'  THEN data_value END)     AS smoking_pct,
        MAX(CASE WHEN measure_id = 'LPA'       THEN data_value END)     AS physical_inactivity_pct,
        MAX(CASE WHEN measure_id = 'ACCESS2'   THEN data_value END)     AS no_doctor_access_pct
    FROM places_health
    GROUP BY fips
)
SELECT
    c.fips,
    c.county_name,
    d.chronic_disease_avg,
    d.diabetes_pct,
    d.obesity_pct,
    d.hypertension_pct,
    d.mental_health_pct,
    d.smoking_pct,
    d.physical_inactivity_pct,
    d.no_doctor_access_pct,
    s.rpl_themes        AS svi_overall,
    s.rpl_theme1        AS svi_socioeconomic,
    s.ep_pov150         AS poverty_pct,
    s.ep_uninsur        AS uninsured_pct,
    s.total_pop
FROM counties c
LEFT JOIN disease_burden d USING (fips)
LEFT JOIN svi s USING (fips);
