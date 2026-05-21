#!/usr/bin/env python3.11
"""
Step 2 — Create SQLite database schema.
"""
import sqlite3, os

DB = os.path.join(os.path.dirname(__file__), "..", "db", "ms_health.db")
os.makedirs(os.path.dirname(DB), exist_ok=True)

SCHEMA = """
-- ── Master county reference ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS counties (
    fips        TEXT PRIMARY KEY,
    county_name TEXT NOT NULL,
    state       TEXT NOT NULL DEFAULT 'MS'
);

-- ── CDC PLACES health outcomes (age-adjusted prevalence per county/measure)
CREATE TABLE IF NOT EXISTS places_health (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fips            TEXT    NOT NULL,
    measure_id      TEXT    NOT NULL,
    measure         TEXT    NOT NULL,
    category        TEXT,
    data_value      REAL,
    low_ci          REAL,
    high_ci         REAL,
    total_pop       INTEGER,
    year            INTEGER,
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- ── CDC Social Vulnerability Index (county-level composite)
CREATE TABLE IF NOT EXISTS svi (
    fips            TEXT PRIMARY KEY,
    county_name     TEXT,
    total_pop       INTEGER,
    -- Overall vulnerability percentile (0=least, 1=most vulnerable)
    rpl_themes      REAL,
    -- Theme 1: Socioeconomic Status (poverty, unemployment, income, education)
    rpl_theme1      REAL,
    -- Theme 2: Household Composition & Disability
    rpl_theme2      REAL,
    -- Theme 3: Minority Status & Language
    rpl_theme3      REAL,
    -- Theme 4: Housing Type & Transportation
    rpl_theme4      REAL,
    -- Raw indicators
    ep_pov150       REAL,   -- % below 150% poverty line
    ep_unemp        REAL,   -- % unemployed
    ep_nohsdp       REAL,   -- % no high school diploma
    ep_uninsur      REAL,   -- % uninsured
    ep_age65        REAL,   -- % age 65+
    ep_disabl       REAL,   -- % with disability
    ep_minrty       REAL,   -- % minority
    FOREIGN KEY (fips) REFERENCES counties(fips)
);

-- ── Derived: combined burden score view ────────────────────────────────────
CREATE VIEW IF NOT EXISTS county_burden AS
WITH disease_burden AS (
    SELECT
        fips,
        AVG(CASE WHEN measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA') THEN data_value END) AS chronic_disease_avg,
        MAX(CASE WHEN measure_id = 'DIABETES'  THEN data_value END) AS diabetes_pct,
        MAX(CASE WHEN measure_id = 'OBESITY'   THEN data_value END) AS obesity_pct,
        MAX(CASE WHEN measure_id = 'BPHIGH'    THEN data_value END) AS hypertension_pct,
        MAX(CASE WHEN measure_id = 'MHLTH'     THEN data_value END) AS mental_health_pct,
        MAX(CASE WHEN measure_id = 'CSMOKING'  THEN data_value END) AS smoking_pct,
        MAX(CASE WHEN measure_id = 'LPA'       THEN data_value END) AS physical_inactivity_pct,
        MAX(CASE WHEN measure_id = 'ACCESS2'   THEN data_value END) AS no_doctor_access_pct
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
    s.rpl_theme2        AS svi_household,
    s.rpl_theme3        AS svi_minority,
    s.rpl_theme4        AS svi_housing,
    s.ep_pov150         AS poverty_pct,
    s.ep_uninsur        AS uninsured_pct,
    s.total_pop
FROM counties c
LEFT JOIN disease_burden d USING (fips)
LEFT JOIN svi s USING (fips);
"""


def build_schema():
    conn = sqlite3.connect(DB)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    print(f"Schema created → {DB}")


if __name__ == "__main__":
    build_schema()
