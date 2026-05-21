#!/usr/bin/env python3.11
"""
Mississippi County Health Vulnerability Dashboard
Gulf South Center Hack-a-thon 2026 — Round 1
Author: Mustaqim Nishat
"""
import streamlit as st
import sqlite3, os, json
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# ── Config ───────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MS Health Vulnerability Dashboard",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE = os.path.dirname(__file__)
DB   = os.path.join(BASE, "db", "ms_health.db")
GEOJSON_PATH = os.path.join(BASE, "data", "raw", "us_counties.geojson")

CLUSTER_COLORS = {
    "Critical Need":    "#c0392b",
    "High Burden":      "#e67e22",
    "Moderate Burden":  "#f1c40f",
    "Lower Burden":     "#27ae60",
}

# ── Data loading ─────────────────────────────────────────────────────────────
@st.cache_data
def load_geojson():
    with open(GEOJSON_PATH) as f:
        gj = json.load(f)
    gj["features"] = [ft for ft in gj["features"] if ft["id"].startswith("28")]
    return gj

@st.cache_data
def load_main():
    conn = sqlite3.connect(DB)
    df = pd.read_sql("""
        SELECT
            c.fips, c.county_name,
            cb.chronic_disease_avg,
            cb.diabetes_pct, cb.obesity_pct, cb.hypertension_pct,
            cb.mental_health_pct, cb.physical_inactivity_pct,
            cb.smoking_pct, cb.no_doctor_access_pct,
            cb.svi_overall, cb.svi_socioeconomic,
            cb.poverty_pct, cb.uninsured_pct, cb.total_pop,
            COALESCE(cl.cluster, 'Unknown') AS cluster,
            COALESCE(sa.pc_hpsa_count, 0)          AS pc_hpsa_count,
            COALESCE(sa.pc_max_score, 0)            AS pc_max_score,
            COALESCE(sa.composite_shortage_score,0) AS shortage_score,
            COALESCE(sa.shortage_tier, 'No Data')   AS shortage_tier,
            ROUND((cb.chronic_disease_avg / 100.0) *
                  (1 + COALESCE(cb.svi_overall, 0.5)), 4) AS compound_burden
        FROM county_burden cb
        JOIN counties c USING(fips)
        LEFT JOIN county_clusters cl USING(fips)
        LEFT JOIN shortage_areas sa USING(fips)
        ORDER BY compound_burden DESC
    """, conn)
    conn.close()
    return df

@st.cache_data
def load_all_measures():
    conn = sqlite3.connect(DB)
    df = pd.read_sql("""
        SELECT c.county_name, ph.measure, ph.measure_id, ph.data_value
        FROM places_health ph JOIN counties c USING(fips)
        ORDER BY c.county_name, ph.measure
    """, conn)
    conn.close()
    return df

# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.image("https://www.usm.edu/sites/all/themes/usm/images/logo.png",
                 use_container_width=True) if False else None
st.sidebar.title("MS Health Vulnerability")
st.sidebar.caption("Gulf South Center Hack-a-thon 2026")

page = st.sidebar.radio(
    "Navigate",
    ["Overview", "County Explorer", "Cluster Analysis", "Provider Shortage", "Data & Methods"],
    index=0,
)

df = load_main()
geojson = load_geojson()

# ── Page: Overview ───────────────────────────────────────────────────────────
if page == "Overview":
    st.title("Mississippi County Health Vulnerability Analysis")
    st.markdown(
        "**Which Mississippi counties face simultaneously high chronic disease burden "
        "AND high social vulnerability?**  \n"
        "Data: CDC PLACES 2024 · CDC SVI 2022 · HRSA HPSA 2024 · 82 counties"
    )

    # KPI row
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Avg Diabetes Rate", f"{df.diabetes_pct.mean():.1f}%", "vs 11% national")
    c2.metric("Avg Obesity Rate",  f"{df.obesity_pct.mean():.1f}%", "vs 35% national")
    c3.metric("Critical Need Counties", int((df.cluster == "Critical Need").sum()))
    c4.metric("Avg SVI (MS)",      f"{df.svi_overall.mean():.3f}", "0=safe 1=vulnerable")
    c5.metric("Counties w/ HPSA", int((df.pc_hpsa_count > 0).sum()), "primary care shortage")

    st.divider()

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.subheader("Compound Burden Score by County")
        st.caption("Disease prevalence × vulnerability amplifier — darker = higher priority need")
        fig = px.choropleth(
            df, geojson=geojson, locations="fips",
            color="compound_burden",
            color_continuous_scale="YlOrRd",
            hover_name="county_name",
            hover_data={
                "chronic_disease_avg": ":.2f",
                "svi_overall": ":.3f",
                "compound_burden": ":.4f",
                "cluster": True,
                "fips": False,
            },
            labels={"compound_burden": "Compound Score",
                    "chronic_disease_avg": "Avg Chronic Disease %",
                    "svi_overall": "SVI Overall"},
        )
        fig.update_geos(fitbounds="locations", visible=False)
        fig.update_layout(margin={"r":0,"t":0,"l":0,"b":0}, height=420,
                          coloraxis_colorbar=dict(title="Score"))
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Top 10 Highest Burden Counties")
        top10 = df.head(10)[["county_name","chronic_disease_avg","svi_overall","cluster","compound_burden"]].copy()
        top10.columns = ["County","Avg Disease %","SVI","Cluster","Compound Score"]
        top10["Avg Disease %"] = top10["Avg Disease %"].round(1)
        top10["SVI"] = top10["SVI"].round(3)
        top10["Compound Score"] = top10["Compound Score"].round(4)
        st.dataframe(top10, use_container_width=True, hide_index=True,
                     column_config={
                         "Cluster": st.column_config.TextColumn(
                             "Cluster",
                             help="K-Means risk cluster"
                         )
                     })

        st.subheader("Double-Burden Summary")
        double = df[(df.cluster == "Critical Need")]
        st.markdown(f"""
        - **{len(double)} counties** in Critical Need cluster
        - Avg chronic disease: **{double.chronic_disease_avg.mean():.1f}%**
        - Avg SVI: **{double.svi_overall.mean():.3f}**
        - Avg poverty: **{double.poverty_pct.mean():.1f}%**
        - Avg uninsured: **{double.uninsured_pct.mean():.1f}%**
        """)

    st.divider()

    # Side-by-side maps: diabetes vs SVI
    st.subheader("Disease Burden vs Social Vulnerability")
    m1, m2 = st.columns(2)
    with m1:
        fig1 = px.choropleth(df, geojson=geojson, locations="fips",
                             color="diabetes_pct", color_continuous_scale="Reds",
                             hover_name="county_name",
                             hover_data={"diabetes_pct": ":.1f", "fips": False},
                             labels={"diabetes_pct": "Diabetes %"},
                             title="Diabetes Prevalence (%)")
        fig1.update_geos(fitbounds="locations", visible=False)
        fig1.update_layout(margin={"r":0,"t":40,"l":0,"b":0}, height=350)
        st.plotly_chart(fig1, use_container_width=True)
    with m2:
        fig2 = px.choropleth(df, geojson=geojson, locations="fips",
                             color="svi_overall", color_continuous_scale="OrRd",
                             range_color=[0,1],
                             hover_name="county_name",
                             hover_data={"svi_overall": ":.3f", "poverty_pct": ":.1f", "fips": False},
                             labels={"svi_overall": "SVI Overall"},
                             title="Social Vulnerability Index")
        fig2.update_geos(fitbounds="locations", visible=False)
        fig2.update_layout(margin={"r":0,"t":40,"l":0,"b":0}, height=350)
        st.plotly_chart(fig2, use_container_width=True)


# ── Page: County Explorer ─────────────────────────────────────────────────────
elif page == "County Explorer":
    st.title("County Explorer")
    st.caption("Select any Mississippi county to see its full health and vulnerability profile.")

    all_measures = load_all_measures()

    col_sel, col_cmp = st.columns([1, 1])
    with col_sel:
        county_a = st.selectbox("County A", sorted(df.county_name.tolist()), index=0)
    with col_cmp:
        county_b = st.selectbox("County B (compare)", ["None"] + sorted(df.county_name.tolist()), index=0)

    def show_county(county_name):
        row = df[df.county_name == county_name].iloc[0]
        cluster_color = CLUSTER_COLORS.get(row["cluster"], "#888")
        st.markdown(f"### {county_name}")
        st.markdown(
            f'<span style="background:{cluster_color};color:white;padding:3px 10px;'
            f'border-radius:12px;font-size:13px;font-weight:600">'
            f'{row["cluster"]}</span>', unsafe_allow_html=True
        )
        st.caption(f"Population: {int(row.total_pop or 0):,} | FIPS: {row.fips}")
        st.markdown("---")

        ka, kb, kc = st.columns(3)
        ka.metric("Compound Burden Score", f"{row.compound_burden:.4f}")
        kb.metric("SVI Overall", f"{row.svi_overall:.3f}")
        kc.metric("Shortage Score", f"{row.shortage_score:.0f}/25")

        measures = all_measures[all_measures.county_name == county_name].dropna(subset=["data_value"])
        if not measures.empty:
            fig = px.bar(
                measures.sort_values("data_value", ascending=True),
                x="data_value", y="measure",
                orientation="h",
                color="data_value",
                color_continuous_scale="Reds",
                labels={"data_value": "Prevalence (%)", "measure": ""},
                title=f"All Health Measures — {county_name}",
            )
            fig.update_layout(showlegend=False, height=420,
                              coloraxis_showscale=False,
                              margin={"l": 180, "r": 10, "t": 40, "b": 20})
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("**SVI Theme Breakdown**")
        svi_rows = pd.DataFrame({
            "Theme": ["Socioeconomic", "Household Comp.", "Minority Status", "Housing/Transport", "Overall"],
            "Score": [row.svi_socioeconomic, None, None, None, row.svi_overall],
        }).dropna()
        for _, r in svi_rows.iterrows():
            pct = int(r.Score * 100)
            color = "#c0392b" if pct >= 75 else "#e67e22" if pct >= 50 else "#27ae60"
            st.markdown(
                f'<div style="margin:4px 0">'
                f'<b>{r.Theme}</b>: '
                f'<span style="color:{color};font-weight:700">{pct}th percentile</span>'
                f'</div>', unsafe_allow_html=True
            )

    if county_b == "None":
        show_county(county_a)
    else:
        ca, cb = st.columns(2)
        with ca:
            show_county(county_a)
        with cb:
            show_county(county_b)


# ── Page: Cluster Analysis ────────────────────────────────────────────────────
elif page == "Cluster Analysis":
    st.title("K-Means Cluster Analysis")
    st.markdown(
        "Counties clustered into 4 risk tiers using K-Means (k=4) on 8 health and "
        "vulnerability features. Silhouette score: **0.2898** (acceptable for geographic data)."
    )

    # Cluster map
    fig = px.choropleth(
        df, geojson=geojson, locations="fips",
        color="cluster",
        color_discrete_map=CLUSTER_COLORS,
        hover_name="county_name",
        hover_data={"chronic_disease_avg": ":.2f", "svi_overall": ":.3f",
                    "cluster": True, "fips": False},
        category_orders={"cluster": list(CLUSTER_COLORS.keys())},
        labels={"chronic_disease_avg": "Avg Chronic Disease %"},
        title="County Risk Clusters — K-Means (k=4)",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(margin={"r":0,"t":50,"l":0,"b":0}, height=480, legend_title="Cluster")
    st.plotly_chart(fig, use_container_width=True)

    # Cluster profiles — radar chart
    st.subheader("Cluster Profiles")
    features = ["diabetes_pct","obesity_pct","hypertension_pct",
                "mental_health_pct","phys_inactivity_pct","poverty_pct","uninsured_pct"]
    feat_labels = ["Diabetes","Obesity","Hypertension",
                   "Mental Health","Phys. Inactivity","Poverty","Uninsured"]
    summary_radar = df.groupby("cluster")[features].mean()
    cluster_order = ["Critical Need","High Burden","Moderate Burden","Lower Burden"]
    fig_radar = go.Figure()
    for cluster in cluster_order:
        if cluster not in summary_radar.index:
            continue
        vals = summary_radar.loc[cluster, features].tolist()
        vals_c = vals + [vals[0]]
        lbls_c = feat_labels + [feat_labels[0]]
        color = CLUSTER_COLORS[cluster]
        r, g, b = int(color[1:3],16), int(color[3:5],16), int(color[5:7],16)
        fig_radar.add_trace(go.Scatterpolar(
            r=vals_c, theta=lbls_c, fill="toself", name=cluster,
            line=dict(color=color, width=2.5),
            fillcolor=f"rgba({r},{g},{b},0.12)",
            hovertemplate="<b>"+cluster+"</b><br>%{theta}: %{r:.1f}%<extra></extra>",
        ))
    fig_radar.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0,55], gridcolor="#ddd"),
                   angularaxis=dict(tickfont=dict(size=12)),bgcolor="white"),
        legend=dict(orientation="h", yanchor="bottom", y=-0.18, xanchor="center", x=0.5),
        title="Radar Chart — Mean Feature Values by Cluster (larger area = higher burden)",
        template="plotly_white", height=500,
    )
    st.plotly_chart(fig_radar, use_container_width=True)

    # Summary table beneath
    summary = df.groupby("cluster").agg(
        Counties=("county_name","count"),
        Avg_Disease=("chronic_disease_avg","mean"),
        Avg_Diabetes=("diabetes_pct","mean"),
        Avg_SVI=("svi_overall","mean"),
        Avg_Poverty=("poverty_pct","mean"),
        Avg_Uninsured=("uninsured_pct","mean"),
    ).round(2).reset_index()
    summary.columns = ["Cluster","Counties","Avg Disease %","Avg Diabetes %",
                        "Avg SVI","Avg Poverty %","Avg Uninsured %"]
    st.dataframe(summary, use_container_width=True, hide_index=True)

    # County list per cluster
    st.subheader("Counties by Cluster")
    for cluster in list(CLUSTER_COLORS.keys()):
        subset = df[df.cluster == cluster].sort_values("compound_burden", ascending=False)
        color = CLUSTER_COLORS[cluster]
        with st.expander(f"**{cluster}** — {len(subset)} counties", expanded=(cluster == "Critical Need")):
            st.dataframe(
                subset[["county_name","chronic_disease_avg","diabetes_pct",
                         "svi_overall","poverty_pct","compound_burden"]].rename(columns={
                    "county_name": "County",
                    "chronic_disease_avg": "Avg Disease %",
                    "diabetes_pct": "Diabetes %",
                    "svi_overall": "SVI",
                    "poverty_pct": "Poverty %",
                    "compound_burden": "Compound Score",
                }),
                use_container_width=True,
                hide_index=True,
            )

    # Annotated scatter: SVI vs Disease with quadrant shading
    st.subheader("Cluster Separation — SVI vs Chronic Disease Burden")
    scat_df = df.dropna(subset=["svi_overall","chronic_disease_avg"])
    svi_mid  = scat_df.svi_overall.median()
    diab_mid = scat_df.chronic_disease_avg.median()
    fig2 = go.Figure()
    # Quadrant shading
    for x0,x1,y0,y1,col in [
        (svi_mid,1.05, diab_mid, scat_df.chronic_disease_avg.max()+1, "rgba(192,57,43,0.07)"),
        (0,svi_mid,   diab_mid, scat_df.chronic_disease_avg.max()+1, "rgba(241,196,15,0.07)"),
        (svi_mid,1.05, scat_df.chronic_disease_avg.min()-1, diab_mid, "rgba(155,89,182,0.07)"),
        (0,svi_mid,   scat_df.chronic_disease_avg.min()-1, diab_mid, "rgba(39,174,96,0.07)"),
    ]:
        fig2.add_shape(type="rect",x0=x0,x1=x1,y0=y0,y1=y1,
                       fillcolor=col,layer="below",line_width=0)
    fig2.add_annotation(x=0.92,y=scat_df.chronic_disease_avg.max()-0.3,
                        text="<b>Double Burden</b>",showarrow=False,
                        font=dict(size=10,color="#c0392b"),
                        bgcolor="rgba(255,255,255,0.8)")
    # OLS line
    z = np.polyfit(scat_df.svi_overall, scat_df.chronic_disease_avg, 1)
    xl = np.linspace(scat_df.svi_overall.min(), scat_df.svi_overall.max(), 100)
    fig2.add_trace(go.Scatter(x=xl,y=np.polyval(z,xl),mode="lines",
                              line=dict(color="#c0392b",width=2,dash="dash"),
                              name="OLS Trendline"))
    # Median lines
    fig2.add_shape(type="line",x0=svi_mid,x1=svi_mid,
                   y0=scat_df.chronic_disease_avg.min()-0.5,
                   y1=scat_df.chronic_disease_avg.max()+0.5,
                   line=dict(color="#bbb",width=1,dash="dot"))
    fig2.add_shape(type="line",x0=0,x1=1.05,y0=diab_mid,y1=diab_mid,
                   line=dict(color="#bbb",width=1,dash="dot"))
    for cluster, color in CLUSTER_COLORS.items():
        sub = scat_df[scat_df.cluster == cluster]
        if sub.empty: continue
        fig2.add_trace(go.Scatter(
            x=sub.svi_overall, y=sub.chronic_disease_avg,
            mode="markers", name=cluster,
            marker=dict(color=color, size=sub.total_pop.fillna(1)/sub.total_pop.max()*28+7,
                        opacity=0.85, line=dict(color="white",width=1)),
            text=sub.county_name,
            hovertemplate="<b>%{text}</b><br>SVI: %{x:.3f}<br>Avg Disease: %{y:.2f}%<extra></extra>",
        ))
    # Labels for extremes
    for name in ["Holmes","Humphreys","Sharkey","Rankin","Madison"]:
        row = scat_df[scat_df.county_name==name]
        if not row.empty:
            r = row.iloc[0]
            fig2.add_annotation(x=r.svi_overall,y=r.chronic_disease_avg,
                                text=f"  {name}",showarrow=False,
                                font=dict(size=9,color="#444"),xanchor="left")
    fig2.update_layout(
        template="plotly_white", legend_title="Cluster", height=480,
        xaxis=dict(title="Social Vulnerability Index (Overall Percentile)", gridcolor="#eee"),
        yaxis=dict(title="Avg Chronic Disease (%)", gridcolor="#eee"),
        title="K-Means Clusters — SVI vs Chronic Disease Burden (with quadrant analysis)",
    )
    st.plotly_chart(fig2, use_container_width=True)


# ── Page: Provider Shortage ───────────────────────────────────────────────────
elif page == "Provider Shortage":
    st.title("Healthcare Provider Shortage Analysis")
    st.markdown(
        "**HRSA Health Professional Shortage Areas (HPSA)** — Active primary care shortage "
        "designations across Mississippi counties. HPSA score: 0–25, higher = more severe shortage."
    )

    # Shortage map
    fig = px.choropleth(
        df, geojson=geojson, locations="fips",
        color="shortage_score",
        color_continuous_scale="Purples",
        hover_name="county_name",
        hover_data={
            "shortage_score": ":.1f",
            "pc_hpsa_count": ":.0f",
            "pc_max_score": ":.0f",
            "shortage_tier": True,
            "fips": False,
        },
        labels={"shortage_score": "Shortage Score",
                "pc_hpsa_count": "# Active HPSAs",
                "pc_max_score": "Max HPSA Score"},
        title="HRSA Primary Care Shortage Score by County (0–25 scale)",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(margin={"r":0,"t":50,"l":0,"b":0}, height=450)
    st.plotly_chart(fig, use_container_width=True)

    # Triple burden: disease + vulnerability + shortage
    st.subheader("Triple-Burden Counties: Disease + Vulnerability + Provider Shortage")
    triple = df[
        (df.cluster == "Critical Need") &
        (df.shortage_score > 0)
    ].sort_values("compound_burden", ascending=False)
    st.markdown(f"**{len(triple)} counties** face critical disease burden, high social vulnerability, AND confirmed provider shortage.")
    st.dataframe(
        triple[["county_name","chronic_disease_avg","svi_overall","shortage_score","shortage_tier","compound_burden"]].rename(columns={
            "county_name": "County",
            "chronic_disease_avg": "Avg Disease %",
            "svi_overall": "SVI",
            "shortage_score": "Shortage Score",
            "shortage_tier": "Shortage Tier",
            "compound_burden": "Compound Score",
        }),
        use_container_width=True, hide_index=True,
    )

    # Access gap scatter: shortage vs no-doctor-visit
    st.subheader("HPSA Score vs Doctor Visit Gap")
    fig3 = px.scatter(
        df.dropna(subset=["shortage_score","no_doctor_access_pct"]),
        x="shortage_score", y="no_doctor_access_pct",
        color="cluster", color_discrete_map=CLUSTER_COLORS,
        hover_name="county_name",
        size="total_pop",
        category_orders={"cluster": list(CLUSTER_COLORS.keys())},
        labels={
            "shortage_score": "HPSA Composite Shortage Score",
            "no_doctor_access_pct": "% Adults with No Doctor Visit (past year)",
        },
        title="Provider Shortage Score vs Healthcare Utilization Gap",
    )
    fig3.update_layout(template="plotly_white")
    st.plotly_chart(fig3, use_container_width=True)


# ── Page: Data & Methods ─────────────────────────────────────────────────────
elif page == "Data & Methods":
    st.title("Data & Methods")

    st.subheader("Datasets")
    st.markdown("""
    | Dataset | Source | Coverage | Join Key |
    |:---|:---|:---|:---|
    | CDC PLACES 2024 | data.cdc.gov (Socrata API) | 82 MS counties × 13 measures | County FIPS |
    | CDC SVI 2022 | svi.cdc.gov | 875 census tracts → aggregated to 82 counties | County FIPS |
    | HRSA HPSA 2024 | data.hrsa.gov | Active primary care shortage designations | County name |
    """)

    st.subheader("Database Schema")
    st.code("""
counties        (fips PK, county_name, state)
places_health   (id, fips FK, measure_id, measure, data_value, ...)
svi             (fips PK FK, rpl_themes, rpl_theme1-4, ep_pov150, ...)
county_clusters (fips PK FK, cluster)
shortage_areas  (fips PK FK, pc_hpsa_count, pc_max_score, shortage_tier, ...)
VIEW: county_burden  -- unified health + vulnerability profile per county
    """, language="sql")

    st.subheader("Key SQL Techniques")
    st.markdown("""
    - **CTEs** (Common Table Expressions) for multi-step aggregation
    - **Window functions**: `RANK()`, `NTILE(4)` for quartile classification
    - **Conditional aggregation**: `MAX(CASE WHEN measure_id='X' THEN data_value END)`
    - **Compound scoring formula**: `(chronic_avg/100) × (1 + SVI_overall)`
    - **Multi-table JOINs** with LEFT JOIN for nullable relationships
    - **CREATE VIEW** for reusable unified analysis layer
    """)

    st.subheader("Machine Learning")
    st.markdown("""
    **K-Means Clustering (k=4)**
    - Features: diabetes, obesity, hypertension, mental health, physical inactivity, SVI overall, poverty rate, uninsured rate
    - Preprocessing: StandardScaler (zero mean, unit variance)
    - k=4 chosen for interpretability (k=2 had best silhouette of 0.38; k=4 = 0.29, acceptable)
    - PCA visualization confirms cluster separation in 2D
    - Cluster names assigned by ranking centroids on chronic disease burden (highest → Critical Need)
    """)

    st.subheader("Methodological Notes")
    st.markdown("""
    - **SVI 2022 vs PLACES 2024**: SVI is released every 2 years; 2022 is the most recent CDC release. A 2024 edition does not yet exist at the standard CDC URL (verified). County vulnerability rankings are generally stable across 2-year cycles.
    - **Tract-to-county aggregation**: SVI data was census tract level (875 tracts). County FIPS extracted from first 5 digits of 11-digit tract FIPS. Percentile scores averaged; population summed.
    - **CDC sentinel value -999**: Replaced with NULL before aggregation to prevent distortion.
    - **HPSA score**: 0–25 scale where higher = more severe shortage. Only active designations (Status = "Designated") included.
    """)

    st.subheader("Reproducibility")
    st.code("""
pip install pandas requests plotly statsmodels scikit-learn streamlit geopandas kaleido

python3.11 src/01_fetch_data.py    # Download CDC PLACES + SVI
python3.11 src/02_build_schema.py  # Create SQLite schema
python3.11 src/03_load_data.py     # Clean and load
python3.11 src/04_analysis.py      # Run SQL queries
python3.11 src/05_visualize.py     # Generate static charts
python3.11 src/06_clustering.py    # K-Means clustering
python3.11 src/07_fetch_hrsa.py    # Fetch HRSA data
python3.11 src/07b_load_hrsa.py    # Load HRSA to DB
streamlit run app.py               # Launch dashboard
    """, language="bash")
