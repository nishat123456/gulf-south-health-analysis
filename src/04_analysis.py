#!/usr/bin/env python3.11
"""
Step 4 — SQL analysis queries. Prints results and exports to CSV.
"""
import sqlite3, os, pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
PROC = os.path.join(BASE, "data", "processed")
os.makedirs(PROC, exist_ok=True)

QUERIES = {}


def q(name, title, sql):
    QUERIES[name] = (title, sql)


# ── Q1: Top 15 counties by chronic disease burden (composite avg) ────────────
q("top_burden", "Top 15 MS Counties by Composite Chronic Disease Burden", """
WITH all_measures AS (
    SELECT fips, measure_id, data_value FROM places_health
),
disease_avg AS (
    SELECT
        fips,
        ROUND(AVG(CASE WHEN measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
                       THEN data_value END), 2) AS chronic_avg,
        ROUND(MAX(CASE WHEN measure_id = 'DIABETES'  THEN data_value END), 1) AS diabetes_pct,
        ROUND(MAX(CASE WHEN measure_id = 'OBESITY'   THEN data_value END), 1) AS obesity_pct,
        ROUND(MAX(CASE WHEN measure_id = 'BPHIGH'    THEN data_value END), 1) AS hypertension_pct,
        ROUND(MAX(CASE WHEN measure_id = 'MHLTH'     THEN data_value END), 1) AS mental_health_pct,
        ROUND(MAX(CASE WHEN measure_id = 'LPA'       THEN data_value END), 1) AS phys_inactivity_pct
    FROM all_measures
    GROUP BY fips
)
SELECT
    c.county_name,
    d.chronic_avg,
    d.diabetes_pct,
    d.obesity_pct,
    d.hypertension_pct,
    d.mental_health_pct,
    d.phys_inactivity_pct,
    RANK() OVER (ORDER BY d.chronic_avg DESC) AS burden_rank
FROM disease_avg d
JOIN counties c USING (fips)
ORDER BY d.chronic_avg DESC
LIMIT 15
""")


# ── Q2: Double-burden counties (top quartile SVI AND top quartile disease) ──
q("double_burden", "Double-Burden Counties: High Disease AND High Vulnerability", """
WITH disease_rank AS (
    SELECT
        fips,
        AVG(data_value) AS chronic_avg,
        NTILE(4) OVER (ORDER BY AVG(data_value) DESC) AS disease_quartile
    FROM places_health
    WHERE measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
    GROUP BY fips
),
svi_rank AS (
    SELECT
        fips,
        rpl_themes,
        NTILE(4) OVER (ORDER BY rpl_themes DESC) AS svi_quartile
    FROM svi
    WHERE rpl_themes >= 0
)
SELECT
    c.county_name,
    ROUND(d.chronic_avg, 2)  AS chronic_disease_avg_pct,
    ROUND(s.rpl_themes, 3)   AS svi_overall_percentile,
    d.disease_quartile,
    s.svi_quartile,
    ROUND((d.chronic_avg / 100.0) * (1 + s.rpl_themes), 4) AS compound_burden_score
FROM disease_rank d
JOIN svi_rank s USING (fips)
JOIN counties c USING (fips)
WHERE d.disease_quartile = 1 AND s.svi_quartile = 1
ORDER BY compound_burden_score DESC
""")


# ── Q3: Diabetes vs Poverty correlation (county-level) ───────────────────────
q("diabetes_poverty", "Diabetes Rates vs Poverty Rates by County", """
SELECT
    c.county_name,
    ROUND(ph.data_value, 1)  AS diabetes_pct,
    ROUND(s.ep_pov150, 1)    AS poverty_pct,
    ROUND(s.ep_uninsur, 1)   AS uninsured_pct,
    ROUND(s.rpl_theme1, 3)   AS socioeconomic_vulnerability,
    RANK() OVER (ORDER BY ph.data_value DESC) AS diabetes_rank
FROM places_health ph
JOIN counties c USING (fips)
LEFT JOIN svi s USING (fips)
WHERE ph.measure_id = 'DIABETES'
ORDER BY ph.data_value DESC
""")


# ── Q4: Mental health burden by SVI socioeconomic quartile ───────────────────
q("mental_by_svi", "Mental Health Burden by Socioeconomic Vulnerability Quartile", """
WITH svi_buckets AS (
    SELECT
        fips,
        CASE
            WHEN rpl_theme1 >= 0.75 THEN 'Q1 — Most Vulnerable'
            WHEN rpl_theme1 >= 0.50 THEN 'Q2 — High Vulnerability'
            WHEN rpl_theme1 >= 0.25 THEN 'Q3 — Moderate Vulnerability'
            ELSE                         'Q4 — Low Vulnerability'
        END AS vulnerability_tier,
        rpl_theme1
    FROM svi
    WHERE rpl_theme1 >= 0
),
mental_health AS (
    SELECT fips, data_value AS mental_health_pct
    FROM places_health
    WHERE measure_id = 'MHLTH'
)
SELECT
    vulnerability_tier,
    COUNT(*)                            AS county_count,
    ROUND(AVG(mental_health_pct), 2)   AS avg_mental_health_burden_pct,
    ROUND(MIN(mental_health_pct), 2)   AS min_pct,
    ROUND(MAX(mental_health_pct), 2)   AS max_pct
FROM svi_buckets sb
JOIN mental_health mh USING (fips)
GROUP BY vulnerability_tier
ORDER BY AVG(mental_health_pct) DESC
""")


# ── Q5: Healthcare access gap — counties with worst doctor access + high need
q("access_gap", "Healthcare Access Gap: High Disease Burden, Low Access", """
WITH access AS (
    SELECT fips, data_value AS no_doctor_pct
    FROM places_health WHERE measure_id = 'ACCESS2'
),
disease AS (
    SELECT fips, AVG(data_value) AS chronic_avg
    FROM places_health
    WHERE measure_id IN ('DIABETES','OBESITY','BPHIGH','CHD','STROKE','COPD')
    GROUP BY fips
)
SELECT
    c.county_name,
    ROUND(a.no_doctor_pct, 1)  AS pct_no_doctor_visit,
    ROUND(d.chronic_avg, 2)    AS chronic_disease_avg_pct,
    ROUND(s.ep_uninsur, 1)     AS uninsured_pct,
    ROUND(s.rpl_themes, 3)     AS svi_overall,
    -- Access gap score: high disease + low access + high uninsured
    ROUND(
        (d.chronic_avg / 100.0) * (a.no_doctor_pct / 100.0) * (1 + COALESCE(s.ep_uninsur, 20) / 100.0),
        5
    ) AS access_gap_score
FROM access a
JOIN disease d USING (fips)
JOIN counties c USING (fips)
LEFT JOIN svi s USING (fips)
ORDER BY access_gap_score DESC
LIMIT 15
""")


# ── Q6: State-wide summary statistics ────────────────────────────────────────
q("ms_summary", "Mississippi Statewide Health Summary", """
SELECT
    ph.measure,
    ph.measure_id,
    COUNT(DISTINCT ph.fips)          AS counties_reporting,
    ROUND(AVG(ph.data_value), 2)     AS state_avg_pct,
    ROUND(MIN(ph.data_value), 2)     AS min_pct,
    ROUND(MAX(ph.data_value), 2)     AS max_pct,
    ROUND(MAX(ph.data_value) - MIN(ph.data_value), 2) AS county_spread
FROM places_health ph
WHERE ph.measure_id IN (
    'DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE',
    'COPD','CASTHMA','MHLTH','CSMOKING','LPA','ACCESS2','SLEEP'
)
GROUP BY ph.measure_id, ph.measure
ORDER BY state_avg_pct DESC
""")


def run_all():
    conn = sqlite3.connect(DB)
    results = {}
    for name, (title, sql) in QUERIES.items():
        print(f"\n{'='*60}")
        print(f"  {title}")
        print('='*60)
        try:
            df = pd.read_sql_query(sql, conn)
            print(df.to_string(index=False))
            out = os.path.join(PROC, f"{name}.csv")
            df.to_csv(out, index=False)
            results[name] = df
        except Exception as e:
            print(f"  Query failed: {e}")
    conn.close()
    return results


if __name__ == "__main__":
    run_all()
