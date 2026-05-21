#!/usr/bin/env python3.11
"""
Step 5 — Generate visualizations: choropleth maps, scatter plots, bar charts.
"""
import sqlite3, os, json, urllib.request
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE  = os.path.join(os.path.dirname(__file__), "..")
DB    = os.path.join(BASE, "db", "ms_health.db")
PROC  = os.path.join(BASE, "data", "processed")
VIZ   = os.path.join(BASE, "visualizations")
os.makedirs(VIZ, exist_ok=True)

PLOTLY_TEMPLATE = "plotly_white"
MS_FIPS_PREFIX  = "28"


def get_conn():
    return sqlite3.connect(DB)


def load_geojson():
    """Load US counties GeoJSON, filter to Mississippi (FIPS 28xxx)."""
    geojson_path = os.path.join(BASE, "data", "raw", "us_counties.geojson")
    if not os.path.exists(geojson_path):
        print("  Downloading US counties GeoJSON...")
        url = "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"
        urllib.request.urlretrieve(url, geojson_path)
    with open(geojson_path) as f:
        geojson = json.load(f)
    # Filter to Mississippi
    geojson["features"] = [
        feat for feat in geojson["features"]
        if feat["id"].startswith(MS_FIPS_PREFIX)
    ]
    return geojson


# ── 1. Choropleth: Diabetes Rate by County ───────────────────────────────────
def map_diabetes():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT c.fips, c.county_name,
               ROUND(ph.data_value, 1) AS diabetes_pct
        FROM places_health ph
        JOIN counties c USING(fips)
        WHERE ph.measure_id = 'DIABETES'
    """, conn)
    conn.close()

    geojson = load_geojson()
    fig = px.choropleth(
        df, geojson=geojson, locations="fips",
        color="diabetes_pct",
        color_continuous_scale="Reds",
        range_color=(df.diabetes_pct.min(), df.diabetes_pct.max()),
        hover_name="county_name",
        hover_data={"diabetes_pct": True, "fips": False},
        labels={"diabetes_pct": "Diabetes (%)"},
        title="<b>Diabetes Prevalence by Mississippi County</b><br><sup>Age-Adjusted % — CDC PLACES 2024</sup>",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        margin={"r": 0, "t": 80, "l": 0, "b": 0},
        coloraxis_colorbar=dict(title="Diabetes %"),
    )
    out = os.path.join(VIZ, "01_diabetes_map.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=700, scale=2)
    print(f"  Saved: {out}")


# ── 2. Choropleth: Social Vulnerability Index ────────────────────────────────
def map_svi():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT s.fips, c.county_name,
               ROUND(s.rpl_themes, 3)  AS svi_overall,
               ROUND(s.ep_pov150, 1)   AS poverty_pct,
               ROUND(s.ep_uninsur, 1)  AS uninsured_pct
        FROM svi s JOIN counties c USING(fips)
        WHERE s.rpl_themes >= 0
    """, conn)
    conn.close()
    if df.empty:
        print("  SVI data not available — skipping SVI map")
        return

    geojson = load_geojson()
    fig = px.choropleth(
        df, geojson=geojson, locations="fips",
        color="svi_overall",
        color_continuous_scale="OrRd",
        range_color=(0, 1),
        hover_name="county_name",
        hover_data={"svi_overall": ":.3f", "poverty_pct": True, "uninsured_pct": True, "fips": False},
        labels={"svi_overall": "SVI Percentile"},
        title="<b>Social Vulnerability Index by Mississippi County</b><br><sup>CDC SVI 2022 — Overall Percentile (0=Least, 1=Most Vulnerable)</sup>",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(template=PLOTLY_TEMPLATE, margin={"r": 0, "t": 80, "l": 0, "b": 0})
    out = os.path.join(VIZ, "02_svi_map.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=700, scale=2)
    print(f"  Saved: {out}")


# ── 3. Scatter: SVI vs Diabetes ──────────────────────────────────────────────
def scatter_svi_diabetes():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT
            c.county_name,
            ph.data_value  AS diabetes_pct,
            s.rpl_themes   AS svi_overall,
            s.ep_pov150    AS poverty_pct,
            s.ep_uninsur   AS uninsured_pct,
            s.total_pop
        FROM places_health ph
        JOIN counties c USING(fips)
        JOIN svi s USING(fips)
        WHERE ph.measure_id = 'DIABETES'
          AND s.rpl_themes >= 0
    """, conn)
    conn.close()
    if df.empty:
        print("  No joined data for scatter — skipping")
        return

    fig = px.scatter(
        df, x="svi_overall", y="diabetes_pct",
        size="total_pop", color="poverty_pct",
        hover_name="county_name",
        hover_data={"uninsured_pct": True, "total_pop": ":,"},
        color_continuous_scale="Plasma",
        trendline="ols",
        labels={
            "svi_overall": "Social Vulnerability Index (Overall Percentile)",
            "diabetes_pct": "Diabetes Prevalence (%)",
            "poverty_pct": "Poverty Rate (%)",
            "total_pop": "Population",
        },
        title="<b>Social Vulnerability vs Diabetes Prevalence</b><br><sup>Mississippi Counties — Bubble size = Population | Color = Poverty Rate</sup>",
    )
    fig.update_layout(template=PLOTLY_TEMPLATE)
    out = os.path.join(VIZ, "03_svi_vs_diabetes_scatter.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1000, height=650, scale=2)
    print(f"  Saved: {out}")


# ── 4. Bar: Top 15 counties by composite chronic disease burden ───────────────
def bar_top_burden():
    path = os.path.join(PROC, "top_burden.csv")
    if not os.path.exists(path):
        print("  top_burden.csv missing — run 04_analysis.py first")
        return
    df = pd.read_csv(path)

    fig = go.Figure()
    measures = [
        ("diabetes_pct",      "Diabetes",          "#e74c3c"),
        ("obesity_pct",       "Obesity",            "#e67e22"),
        ("hypertension_pct",  "Hypertension",       "#9b59b6"),
        ("mental_health_pct", "Poor Mental Health", "#3498db"),
        ("phys_inactivity_pct","Physical Inactivity","#2ecc71"),
    ]
    for col, label, color in measures:
        if col in df.columns:
            fig.add_trace(go.Bar(
                name=label,
                x=df["county_name"],
                y=df[col],
                marker_color=color,
            ))
    fig.update_layout(
        barmode="group",
        title="<b>Top 15 Mississippi Counties — Chronic Disease Burden</b><br><sup>Age-Adjusted Prevalence (%) by Condition — CDC PLACES 2024</sup>",
        xaxis_title="County",
        yaxis_title="Prevalence (%)",
        xaxis_tickangle=-45,
        template=PLOTLY_TEMPLATE,
        legend_title="Health Measure",
        height=600,
    )
    out = os.path.join(VIZ, "04_top_burden_bar.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1200, height=650, scale=2)
    print(f"  Saved: {out}")


# ── 5. Choropleth: Compound Burden Score (disease × vulnerability) ────────────
def map_compound_burden():
    conn = get_conn()
    df = pd.read_sql("""
        WITH disease AS (
            SELECT fips,
                   AVG(data_value) AS chronic_avg
            FROM places_health
            WHERE measure_id IN ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
            GROUP BY fips
        )
        SELECT
            c.fips,
            c.county_name,
            ROUND(d.chronic_avg, 2)                               AS chronic_avg_pct,
            ROUND(s.rpl_themes, 3)                                AS svi_overall,
            ROUND(
                (d.chronic_avg / 100.0) * (1 + COALESCE(s.rpl_themes, 0.5)),
            4) AS compound_burden
        FROM disease d
        JOIN counties c USING(fips)
        LEFT JOIN svi s USING(fips)
        ORDER BY compound_burden DESC
    """, conn)
    conn.close()

    geojson = load_geojson()
    fig = px.choropleth(
        df, geojson=geojson, locations="fips",
        color="compound_burden",
        color_continuous_scale="YlOrRd",
        hover_name="county_name",
        hover_data={
            "chronic_avg_pct": ":.1f",
            "svi_overall": ":.3f",
            "compound_burden": ":.4f",
            "fips": False,
        },
        labels={"compound_burden": "Compound Burden Score"},
        title="<b>Compound Health Burden Score — Mississippi Counties</b><br>"
              "<sup>Combined Disease Prevalence × Social Vulnerability — Darker = Higher Need</sup>",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(template=PLOTLY_TEMPLATE, margin={"r": 0, "t": 90, "l": 0, "b": 0})
    out = os.path.join(VIZ, "05_compound_burden_map.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=700, scale=2)
    print(f"  Saved: {out}")


# ── 6. Heatmap: Health measures correlation across top-burden counties ─────────
def heatmap_measures():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT
            c.county_name,
            MAX(CASE WHEN measure_id='DIABETES'  THEN data_value END) AS Diabetes,
            MAX(CASE WHEN measure_id='OBESITY'   THEN data_value END) AS Obesity,
            MAX(CASE WHEN measure_id='BPHIGH'    THEN data_value END) AS Hypertension,
            MAX(CASE WHEN measure_id='MHLTH'     THEN data_value END) AS MentalHealth,
            MAX(CASE WHEN measure_id='CSMOKING'  THEN data_value END) AS Smoking,
            MAX(CASE WHEN measure_id='LPA'       THEN data_value END) AS PhysInactivity,
            MAX(CASE WHEN measure_id='ACCESS2'   THEN data_value END) AS NoDocVisit,
            MAX(CASE WHEN measure_id='SLEEP'     THEN data_value END) AS SleepDepriv
        FROM places_health
        JOIN counties c USING(fips)
        GROUP BY c.county_name
        HAVING Diabetes IS NOT NULL
        ORDER BY Diabetes DESC
        LIMIT 20
    """, conn)
    conn.close()

    df = df.set_index("county_name").dropna(axis=1, how="all")
    fig = px.imshow(
        df.T,
        color_continuous_scale="Reds",
        title="<b>Health Measure Heatmap — Top 20 Counties by Diabetes Rate</b><br>"
              "<sup>Age-Adjusted Prevalence (%) — CDC PLACES 2024</sup>",
        labels=dict(color="Prevalence (%)"),
        aspect="auto",
    )
    fig.update_layout(template=PLOTLY_TEMPLATE, height=500,
                      xaxis_tickangle=-45)
    out = os.path.join(VIZ, "06_heatmap_measures.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1200, height=600, scale=2)
    print(f"  Saved: {out}")


def main():
    print("Generating visualizations...")
    map_diabetes()
    map_svi()
    scatter_svi_diabetes()
    bar_top_burden()
    map_compound_burden()
    heatmap_measures()
    print("\nAll visualizations saved to: visualizations/")


if __name__ == "__main__":
    main()
