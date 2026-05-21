-- ============================================================
-- Mississippi Health Vulnerability Analysis — Key SQL Queries
-- Gulf South Center Hack-a-thon 2026, Round 1
-- Author: Mustaqim Nishat
-- ============================================================


-- ── Query 1: Top 15 counties by composite chronic disease burden ─────────────
-- Uses window function RANK() and conditional aggregation across 8 chronic conditions
WITH all_measures AS (
    SELECT fips, measure_id, data_value FROM places_health
),
disease_avg AS (
    SELECT
        fips,
        ROUND(AVG(CASE WHEN measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
                       THEN data_value END), 2)                          AS chronic_avg,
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
LIMIT 15;


-- ── Query 2: Double-burden counties (top quartile disease AND vulnerability) ──
-- Uses NTILE(4) window function to identify counties in worst quartile for both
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
    -- Compound burden: combines disease prevalence and vulnerability magnitude
    ROUND((d.chronic_avg / 100.0) * (1 + s.rpl_themes), 4) AS compound_burden_score
FROM disease_rank d
JOIN svi_rank s USING (fips)
JOIN counties c USING (fips)
WHERE d.disease_quartile = 1 AND s.svi_quartile = 1
ORDER BY compound_burden_score DESC;


-- ── Query 3: Diabetes prevalence vs poverty and uninsured rates ───────────────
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
ORDER BY ph.data_value DESC;


-- ── Query 4: Mental health burden stratified by socioeconomic vulnerability ───
-- Groups counties into vulnerability tiers; compares mental health burden across tiers
WITH svi_buckets AS (
    SELECT
        fips,
        CASE
            WHEN rpl_theme1 >= 0.75 THEN 'Q1 — Most Vulnerable'
            WHEN rpl_theme1 >= 0.50 THEN 'Q2 — High Vulnerability'
            WHEN rpl_theme1 >= 0.25 THEN 'Q3 — Moderate Vulnerability'
            ELSE                         'Q4 — Low Vulnerability'
        END AS vulnerability_tier
    FROM svi WHERE rpl_theme1 >= 0
),
mental_health AS (
    SELECT fips, data_value AS mental_health_pct
    FROM places_health WHERE measure_id = 'MHLTH'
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
ORDER BY AVG(mental_health_pct) DESC;


-- ── Query 5: Healthcare access gap — high burden, low healthcare utilization ──
-- Identifies counties where disease burden is high and doctor access is lowest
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
    ROUND(
        (d.chronic_avg / 100.0) * (a.no_doctor_pct / 100.0) * (1 + COALESCE(s.ep_uninsur, 20) / 100.0),
        5
    ) AS access_gap_score
FROM access a
JOIN disease d USING (fips)
JOIN counties c USING (fips)
LEFT JOIN svi s USING (fips)
ORDER BY access_gap_score DESC
LIMIT 15;


-- ── Query 6: Statewide health summary with county-level spread ────────────────
SELECT
    ph.measure,
    ph.measure_id,
    COUNT(DISTINCT ph.fips)          AS counties_reporting,
    ROUND(AVG(ph.data_value), 2)     AS state_avg_pct,
    ROUND(MIN(ph.data_value), 2)     AS min_county_pct,
    ROUND(MAX(ph.data_value), 2)     AS max_county_pct,
    ROUND(MAX(ph.data_value) - MIN(ph.data_value), 2) AS county_spread
FROM places_health ph
WHERE ph.measure_id IN (
    'DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE',
    'COPD','CASTHMA','MHLTH','CSMOKING','LPA','ACCESS2','SLEEP'
)
GROUP BY ph.measure_id, ph.measure
ORDER BY state_avg_pct DESC;
