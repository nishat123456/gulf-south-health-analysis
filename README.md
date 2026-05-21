# Mississippi County Health Vulnerability Analysis
**Gulf South Center Hack-a-thon 2026 — Round 1**
**Author: Mustaqim Nishat**

---

## Project Overview

This project identifies Mississippi counties facing compounding burdens of chronic disease and social vulnerability — counties where healthcare need is highest and resources are typically most constrained.

**Core question:** Which Mississippi counties face simultaneously high chronic disease burden AND high social vulnerability, and what does that mean for healthcare resource allocation?

**Key finding:** 16 of Mississippi's 82 counties fall in the worst quartile for both chronic disease prevalence AND social vulnerability. Sharkey County leads with a compound burden score of 0.46, combining 24% chronic disease prevalence with a Social Vulnerability Index of 0.928 (92nd percentile nationally). These counties face a structural healthcare access gap: high disease burden, low doctor-visit rates, high uninsured rates — compounded by poverty and limited transportation.

---

## Datasets Used

| Dataset | Source | Coverage | Join Key |
|:---|:---|:---|:---|
| CDC PLACES 2024 | data.cdc.gov (Socrata API) | 82 MS counties × 13 health measures | County FIPS |
| CDC Social Vulnerability Index 2022 | svi.cdc.gov | 875 census tracts → aggregated to 82 counties | County FIPS (first 5 digits of tract FIPS) |
| HRSA HPSA 2024 | data.hrsa.gov | Active primary care, mental health, and dental shortage designations | County name match |

### Health Measures (CDC PLACES)
Diabetes, Obesity, Hypertension, High Cholesterol, Coronary Heart Disease, Stroke, COPD, Asthma, Poor Mental Health, Smoking, Physical Inactivity, No Health Insurance, Short Sleep Duration

### SVI Themes
- **Theme 1:** Socioeconomic Status (poverty, unemployment, income, education)
- **Theme 2:** Household Composition & Disability
- **Theme 3:** Minority Status & Language
- **Theme 4:** Housing Type & Transportation

### HRSA HPSA
- Active Health Professional Shortage Area designations across 3 disciplines: Primary Care, Mental Health, Dental Health
- HPSA Score (0–25 scale, higher = more severe shortage)

---

## Schema Design

```
counties (fips PK, county_name, state)
    │
    ├── places_health (fips FK, measure_id, data_value, ...)
    │
    ├── svi (fips FK PK, rpl_themes, rpl_theme1-4, ep_pov150, ...)
    │
    ├── county_clusters (fips PK FK, cluster)  ← K-Means assignments
    │
    ├── shortage_areas (fips PK FK, pc_hpsa_count, composite_shortage_score, ...)
    │
    └── VIEW: county_burden (unified health + vulnerability profile)
```

**Normalization decisions:**
- SVI data was delivered at census tract level (875 tracts); aggregated to county level using mean for percentile scores and sum for population counts
- PLACES data filtered to age-adjusted prevalence only (removes crude rate duplicates)
- CDC sentinel value -999 replaced with NULL in all SVI numeric columns
- HRSA HPSA data aggregated from designation-level to county-level across 3 disciplines

---

## Key Findings

### 1. Mississippi's Health Burden is Extreme
- Average diabetes rate: **14.8%** (national average ~11%)
- Average obesity rate: **42.8%** (national average ~35%)
- Average hypertension: **43.5%**
- Physical inactivity affects **35.8%** of adults on average

### 2. The Delta is Disproportionately Affected
Holmes, Humphreys, Sharkey, Quitman, Tunica — all Delta counties — consistently rank in the top 10 for every chronic disease measure. Holmes County has the highest diabetes rate at **21.0%**.

### 3. Double-Burden Counties (16 identified)
16 counties are in the worst quartile for BOTH chronic disease AND social vulnerability. These are the highest-priority intervention targets.

### 4. Mental Health Tracks with Poverty
Counties in the most socioeconomically vulnerable quartile average **20.1%** poor mental health days vs **18.1%** in the least vulnerable quartile — a consistent structural pattern across the distribution.

### 5. Healthcare Access Gap is Worst Where Need is Greatest
Issaquena County: 20% of adults had no doctor visit in the past year, combined with 22.9% chronic disease burden and an SVI of 0.884. The counties with the highest access gap scores are overwhelmingly the same counties with the highest disease burden.

### 6. K-Means Clustering Confirms Risk Tiers
K-Means clustering (k=4) on 8 health and vulnerability features identifies 4 distinct risk tiers: Critical Need, High Burden, Moderate Burden, and Lower Burden. The Critical Need cluster aligns geographically with the Mississippi Delta corridor and the double-burden counties identified via SQL quartile analysis.

---

## Analysis Methods

- **Composite disease burden score:** Average of 8 chronic condition prevalence rates per county
- **Compound burden score:** `(chronic_avg / 100) × (1 + SVI_overall)` — combines magnitude and vulnerability
- **Double-burden identification:** NTILE(4) window functions on disease burden and SVI independently; intersection of worst quartile (Q1) in both
- **Stratified mental health analysis:** Counties grouped into SVI quartile tiers; mean mental health burden compared across tiers
- **K-Means clustering:** StandardScaler-normalized features → k=4 with silhouette analysis and PCA visualization
- **HRSA shortage integration:** Composite shortage score across primary care, mental health, and dental designations

---

## SQL Techniques Demonstrated

- Common Table Expressions (CTEs)
- Window functions: `RANK()`, `NTILE(4)`, `OVER (ORDER BY ...)`
- Conditional aggregation: `MAX(CASE WHEN measure_id = 'X' THEN data_value END)`
- Multi-table JOINs with LEFT JOIN for nullable SVI
- Derived scoring formula in SELECT
- CREATE VIEW for reusable analysis layer

---

## Visualizations

| File | Description |
|:---|:---|
| `01_diabetes_map.html/png` | Choropleth: Diabetes rate by county |
| `02_svi_map.html/png` | Choropleth: Social Vulnerability Index |
| `03_scatter_annotated.html/png` | Scatter: SVI vs Diabetes with quadrant shading, OLS trendline, county labels |
| `04_top_burden_lollipop.html/png` | Lollipop: Top 15 counties by chronic disease burden across 5 measures |
| `05_compound_burden_map.html/png` | Choropleth: Compound burden score (disease × vulnerability) |
| `06_heatmap_measures.html/png` | Heatmap: All measures across top 20 counties by diabetes rate |
| `06_heatmap_zscore.html/png` | Heatmap: Z-score normalized measures — cross-measure comparison |
| `07_silhouette_elbow.html/png` | Silhouette score by cluster count (k selection) |
| `08_cluster_map.html/png` | Choropleth: K-Means county risk clusters |
| `09_cluster_radar.html/png` | Radar: Cluster health profiles across all dimensions |
| `10_pca_improved.html/png` | PCA scatter: County clusters in 2D principal component space with loading arrows |

All HTML files are interactive (hover, zoom, filter).

### Interactive Dashboard

Run `streamlit run app.py` to launch a 5-page interactive dashboard:
- **Overview** — Compound burden map, KPI metrics, side-by-side disease vs vulnerability maps
- **County Explorer** — Select and compare any two counties' full health profiles
- **Cluster Analysis** — K-Means cluster map, profiles, and separation scatter
- **Provider Shortage** — HRSA shortage map and triple-burden county identification
- **Data & Methods** — Full methodology, schema, and reproducibility documentation

---

## Setup

```bash
# Python 3.11+ required
pip install pandas requests plotly statsmodels scikit-learn streamlit geopandas kaleido folium mapclassify

# Run full pipeline
cd src/
python3.11 01_fetch_data.py    # Downloads CDC PLACES + SVI (~30 sec)
python3.11 02_build_schema.py  # Creates SQLite database schema
python3.11 03_load_data.py     # Cleans and loads data
python3.11 04_analysis.py      # Runs SQL queries, exports CSVs
python3.11 05_visualize.py     # Generates core visualizations (maps, scatter, bar, heatmap)
python3.11 06_clustering.py    # K-Means clustering + PCA + cluster visualizations
python3.11 07_fetch_hrsa.py    # Fetch HRSA HPSA data
python3.11 07b_load_hrsa.py   # Clean and load HRSA to DB

# Launch interactive dashboard
streamlit run app.py
```

Database: `db/ms_health.db` (SQLite — no server required, open with DB Browser for SQLite)

---

## Methodological Notes

- **SVI 2022 vs PLACES 2024:** SVI is released every 2 years using US Census 5-year ACS estimates. The 2022 edition is the most recent publicly available release from CDC. A 2024 edition would require 2020–2024 ACS data, which was only released by the Census Bureau in late 2025. County-level vulnerability rankings are generally stable across 2-year cycles.
- **Tract-to-county aggregation:** SVI data was at census tract resolution (875 tracts). County FIPS derived from first 5 digits of 11-digit tract FIPS. Percentile scores averaged; population summed.
- **CDC sentinel value -999:** Replaced with NULL before aggregation to prevent distortion.
- **HPSA data:** Only active designations (Status = "Designated") included. Scores on 0–25 scale where higher = more severe shortage.

---

## File Structure

```
Nishat_Mustaqim_Round1/
├── README.md
├── Presentation.pptx            Slide deck for 6-minute presentation
├── app.py                       Streamlit interactive dashboard
├── data/
│   └── processed/               Cleaned CSVs per query + cluster assignments
├── db/
│   └── ms_health.db             SQLite database (5 tables + 1 view)
├── sql/
│   ├── schema.sql               Full schema with comments
│   └── queries.sql              All 6 analytical queries
├── src/
│   ├── 01_fetch_data.py         Fetch CDC PLACES + SVI
│   ├── 02_build_schema.py       Create SQLite schema
│   ├── 03_load_data.py          Clean and load data
│   ├── 04_analysis.py           Run SQL queries, export CSVs
│   ├── 05_visualize.py          Generate core visualizations
│   ├── 05b_visualize_improved.py  Generate improved charts
│   ├── 06_clustering.py         K-Means clustering + PCA
│   ├── 07_fetch_hrsa.py         Fetch HRSA HPSA data
│   ├── 07b_load_hrsa.py         Clean and load HRSA to DB
│   └── run_all.py               Run full pipeline
└── visualizations/
    ├── 01_diabetes_map.html/png
    ├── 02_svi_map.html/png
    ├── 03_scatter_annotated.html/png
    ├── 04_top_burden_lollipop.html/png
    ├── 05_compound_burden_map.html/png
    ├── 06_heatmap_measures.html/png
    ├── 06_heatmap_zscore.html/png
    ├── 07_silhouette_elbow.html/png
    ├── 08_cluster_map.html/png
    ├── 09_cluster_radar.html/png
    └── 10_pca_improved.html/png
```
