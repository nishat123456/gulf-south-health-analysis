#!/usr/bin/env python3.11
"""
Improved visualizations replacing charts 03, 04, 06, 09, 10.
"""
import sqlite3, os
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
VIZ  = os.path.join(BASE, "visualizations")
PROC = os.path.join(BASE, "data", "processed")

CLUSTER_COLORS = {
    "Critical Need":    "#c0392b",
    "High Burden":      "#e67e22",
    "Moderate Burden":  "#3498db",
    "Lower Burden":     "#27ae60",
}

T = "plotly_white"


def get_conn():
    return sqlite3.connect(DB)


# ── Chart 04 replacement: Horizontal lollipop ranked by composite score ───────
def chart_lollipop():
    conn = get_conn()
    df = pd.read_sql("""
        WITH all_m AS (SELECT fips, measure_id, data_value FROM places_health)
        SELECT
            c.county_name,
            ROUND(AVG(CASE WHEN measure_id IN
                ('DIABETES','OBESITY','BPHIGH','HIGHCHOL','CHD','STROKE','COPD','CASTHMA')
                THEN data_value END), 2) AS chronic_avg,
            ROUND(MAX(CASE WHEN measure_id='DIABETES'  THEN data_value END), 1) AS diabetes,
            ROUND(MAX(CASE WHEN measure_id='OBESITY'   THEN data_value END), 1) AS obesity,
            ROUND(MAX(CASE WHEN measure_id='BPHIGH'    THEN data_value END), 1) AS hypertension,
            ROUND(MAX(CASE WHEN measure_id='MHLTH'     THEN data_value END), 1) AS mental_health,
            ROUND(MAX(CASE WHEN measure_id='LPA'       THEN data_value END), 1) AS phys_inactivity,
            COALESCE(cl.cluster, 'Unknown') AS cluster
        FROM all_m
        JOIN counties c USING(fips)
        LEFT JOIN county_clusters cl USING(fips)
        GROUP BY c.fips, c.county_name, cl.cluster
        ORDER BY chronic_avg DESC
        LIMIT 15
    """, conn)
    conn.close()

    df = df.sort_values("chronic_avg", ascending=True)

    fig = go.Figure()

    # Horizontal line (the "stick" of the lollipop)
    for _, row in df.iterrows():
        fig.add_shape(
            type="line",
            x0=0, x1=row["chronic_avg"],
            y0=row["county_name"], y1=row["county_name"],
            line=dict(color=CLUSTER_COLORS.get(row["cluster"], "#888"), width=2),
        )

    # Individual measure dots
    measures = [
        ("diabetes",       "Diabetes",           "#e74c3c", "circle"),
        ("obesity",        "Obesity",             "#e67e22", "square"),
        ("hypertension",   "Hypertension",        "#9b59b6", "diamond"),
        ("mental_health",  "Poor Mental Health",  "#2980b9", "triangle-up"),
        ("phys_inactivity","Physical Inactivity", "#27ae60", "cross"),
    ]
    for col, label, color, symbol in measures:
        fig.add_trace(go.Scatter(
            x=df[col], y=df["county_name"],
            mode="markers",
            name=label,
            marker=dict(color=color, size=10, symbol=symbol,
                        line=dict(color="white", width=1)),
            hovertemplate=f"<b>%{{y}}</b><br>{label}: %{{x:.1f}}%<extra></extra>",
        ))

    # Composite score dot (larger, cluster-colored)
    cluster_color_list = [CLUSTER_COLORS.get(c, "#888") for c in df["cluster"]]
    fig.add_trace(go.Scatter(
        x=df["chronic_avg"], y=df["county_name"],
        mode="markers+text",
        name="Composite Avg",
        marker=dict(color=cluster_color_list, size=16,
                    symbol="circle", line=dict(color="white", width=2)),
        text=[f"  {v:.1f}%" for v in df["chronic_avg"]],
        textposition="middle right",
        textfont=dict(size=10, color="#333"),
        hovertemplate="<b>%{y}</b><br>Composite avg: %{x:.2f}%<extra></extra>",
        showlegend=False,
    ))

    fig.update_layout(
        title=dict(
            text="<b>Top 15 Mississippi Counties — Chronic Disease Burden</b><br>"
                 "<sup>Composite average of 8 conditions (large dot); individual measures shown as symbols</sup>",
            font=dict(size=16),
        ),
        xaxis=dict(title="Prevalence (%)", range=[0, 60], gridcolor="#eee"),
        yaxis=dict(title="", tickfont=dict(size=12)),
        legend=dict(orientation="h", yanchor="bottom", y=-0.18, xanchor="center", x=0.5,
                    font=dict(size=11)),
        template=T,
        height=620,
        margin=dict(l=130, r=80, t=90, b=80),
    )
    out = os.path.join(VIZ, "04_top_burden_lollipop.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1100, height=680, scale=2)
    print(f"  Saved: {out}")


# ── Chart 09 replacement: Radar / spider chart per cluster ────────────────────
def chart_radar():
    df = pd.read_csv(os.path.join(PROC, "county_clusters.csv"))

    features = ["diabetes_pct", "obesity_pct", "hypertension_pct",
                 "mental_health_pct", "phys_inactivity_pct",
                 "poverty_pct", "uninsured_pct"]
    labels   = ["Diabetes", "Obesity", "Hypertension",
                 "Mental Health", "Phys. Inactivity",
                 "Poverty", "Uninsured"]

    summary = df.groupby("cluster")[features].mean()

    cluster_order = ["Critical Need", "High Burden", "Moderate Burden", "Lower Burden"]
    fig = go.Figure()

    for cluster in cluster_order:
        if cluster not in summary.index:
            continue
        vals = summary.loc[cluster, features].tolist()
        vals_closed = vals + [vals[0]]
        labels_closed = labels + [labels[0]]
        color = CLUSTER_COLORS[cluster]
        # Convert #rrggbb to rgba with transparency
        r = int(color[1:3], 16)
        g = int(color[3:5], 16)
        b = int(color[5:7], 16)
        fill_color = f"rgba({r},{g},{b},0.12)"
        fig.add_trace(go.Scatterpolar(
            r=vals_closed,
            theta=labels_closed,
            fill="toself",
            name=cluster,
            line=dict(color=color, width=2.5),
            fillcolor=fill_color,
            hovertemplate="<b>" + cluster + "</b><br>%{theta}: %{r:.1f}%<extra></extra>",
        ))

    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 55],
                tickfont=dict(size=10),
                gridcolor="#ddd",
            ),
            angularaxis=dict(tickfont=dict(size=13, color="#333")),
            bgcolor="white",
        ),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15,
                    xanchor="center", x=0.5, font=dict(size=12)),
        title=dict(
            text="<b>Cluster Health Profiles — Radar Chart</b><br>"
                 "<sup>Mean value per feature (%) by K-Means cluster — larger area = higher burden</sup>",
            font=dict(size=15),
            x=0.5, xanchor="center",
        ),
        template=T,
        height=580,
        margin=dict(l=60, r=60, t=100, b=80),
    )
    out = os.path.join(VIZ, "09_cluster_radar.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=620, scale=2)
    print(f"  Saved: {out}")


# ── Chart 06 replacement: Z-score normalized heatmap with clean labels ─────────
def chart_heatmap_zscore():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT
            c.county_name,
            MAX(CASE WHEN measure_id='DIABETES'  THEN data_value END) AS Diabetes,
            MAX(CASE WHEN measure_id='OBESITY'   THEN data_value END) AS Obesity,
            MAX(CASE WHEN measure_id='BPHIGH'    THEN data_value END) AS Hypertension,
            MAX(CASE WHEN measure_id='MHLTH'     THEN data_value END) AS "Mental Health",
            MAX(CASE WHEN measure_id='CSMOKING'  THEN data_value END) AS Smoking,
            MAX(CASE WHEN measure_id='LPA'       THEN data_value END) AS "Phys. Inactivity",
            MAX(CASE WHEN measure_id='ACCESS2'   THEN data_value END) AS "No Doctor Visit",
            MAX(CASE WHEN measure_id='SLEEP'     THEN data_value END) AS "Sleep Deprivation"
        FROM places_health
        JOIN counties c USING(fips)
        GROUP BY c.county_name
        HAVING Diabetes IS NOT NULL
        ORDER BY Diabetes DESC
        LIMIT 20
    """, conn)
    conn.close()

    df = df.set_index("county_name").dropna(axis=1, how="all")

    # Z-score normalize each ROW (measure) so colors reflect within-measure variation
    raw = df.T.copy()          # measures × counties
    z   = raw.apply(lambda row: (row - row.mean()) / row.std(), axis=1)

    # Hover text: show actual values
    hover = raw.map(lambda v: f"{v:.1f}%" if pd.notna(v) else "")

    fig = go.Figure(data=go.Heatmap(
        z=z.values,
        x=z.columns.tolist(),
        y=z.index.tolist(),
        colorscale="RdYlGn_r",
        zmid=0,
        text=hover.values,
        texttemplate="%{text}",
        textfont=dict(size=9, color="black"),
        hovertemplate="<b>%{y}</b> — %{x}<br>Actual: %{text}<br>Z-score: %{z:.2f}<extra></extra>",
        colorbar=dict(title="Z-score<br>(within measure)", tickfont=dict(size=10)),
    ))

    fig.update_layout(
        title=dict(
            text="<b>Health Measure Heatmap — Top 20 Counties by Diabetes Rate</b><br>"
                 "<sup>Colors show relative burden within each measure (red=high, green=low) — values shown in cells</sup>",
            font=dict(size=14),
        ),
        xaxis=dict(tickangle=-40, tickfont=dict(size=10.5), title=""),
        yaxis=dict(tickfont=dict(size=11.5), title=""),
        template=T,
        height=520,
        margin=dict(l=160, r=120, t=100, b=120),
    )
    out = os.path.join(VIZ, "06_heatmap_zscore.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1300, height=580, scale=2)
    print(f"  Saved: {out}")


# ── Chart 03 improvement: Scatter with outlier labels + quadrant shading ──────
def chart_scatter_annotated():
    conn = get_conn()
    df = pd.read_sql("""
        SELECT
            c.county_name, c.fips,
            ph.data_value  AS diabetes_pct,
            s.rpl_themes   AS svi_overall,
            s.ep_pov150    AS poverty_pct,
            s.ep_uninsur   AS uninsured_pct,
            s.total_pop,
            COALESCE(cl.cluster, 'Unknown') AS cluster
        FROM places_health ph
        JOIN counties c USING(fips)
        JOIN svi s USING(fips)
        LEFT JOIN county_clusters cl USING(fips)
        WHERE ph.measure_id = 'DIABETES' AND s.rpl_themes >= 0
    """, conn)
    conn.close()

    svi_mid  = df.svi_overall.median()
    diab_mid = df.diabetes_pct.median()

    fig = go.Figure()

    # Quadrant background shading
    quadrants = [
        (svi_mid, 1.0,  diab_mid, df.diabetes_pct.max()+1, "#fde8e8", "High Need<br>High Vulnerability"),
        (0,       svi_mid, diab_mid, df.diabetes_pct.max()+1, "#fef9e7", "High Need<br>Lower Vulnerability"),
        (svi_mid, 1.0,  df.diabetes_pct.min()-1, diab_mid, "#fdf2fb", "Lower Need<br>High Vulnerability"),
        (0,       svi_mid, df.diabetes_pct.min()-1, diab_mid, "#eafaf1", "Lower Need<br>Lower Vulnerability"),
    ]
    for x0, x1, y0, y1, color, label in quadrants:
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1,
                      fillcolor=color, opacity=0.5, layer="below", line_width=0)

    # Quadrant labels — positioned away from the dense county clusters
    fig.add_annotation(x=svi_mid + 0.04, y=df.diabetes_pct.max() - 0.3,
                       text="<b>Double Burden</b><br>Priority Intervention",
                       showarrow=False, font=dict(size=10, color="#c0392b"),
                       bgcolor="rgba(255,255,255,0.7)", bordercolor="#c0392b", borderwidth=1,
                       xanchor="left")
    fig.add_annotation(x=0.08, y=df.diabetes_pct.min() + 0.3,
                       text="<b>Lower Risk</b>",
                       showarrow=False, font=dict(size=10, color="#27ae60"),
                       bgcolor="rgba(255,255,255,0.7)", bordercolor="#27ae60", borderwidth=1,
                       xanchor="left")

    # OLS trendline
    z = np.polyfit(df.svi_overall, df.diabetes_pct, 1)
    x_line = np.linspace(df.svi_overall.min(), df.svi_overall.max(), 100)
    y_line = np.polyval(z, x_line)
    fig.add_trace(go.Scatter(x=x_line, y=y_line, mode="lines",
                             line=dict(color="#c0392b", width=2, dash="dash"),
                             name="OLS Trendline", showlegend=True))

    # Scatter by cluster
    for cluster, color in CLUSTER_COLORS.items():
        sub = df[df.cluster == cluster]
        if sub.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sub.svi_overall, y=sub.diabetes_pct,
            mode="markers",
            name=cluster,
            marker=dict(
                color=color, size=sub.total_pop.fillna(1) / sub.total_pop.max() * 30 + 6,
                opacity=0.8, line=dict(color="white", width=1)
            ),
            text=sub.county_name,
            customdata=sub[["poverty_pct","uninsured_pct","total_pop"]].values,
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Diabetes: %{y:.1f}%<br>"
                "SVI: %{x:.3f}<br>"
                "Poverty: %{customdata[0]:.1f}%<br>"
                "Uninsured: %{customdata[1]:.1f}%<br>"
                "Population: %{customdata[2]:,.0f}<extra></extra>"
            ),
        ))

    # Label key counties with arrows to avoid dot overlap
    # (ax, ay) = pixel offset of label FROM the dot
    label_offsets = {
        "Holmes":    (  40, -30),   # top cluster — label above-right
        "Humphreys": ( -70,  30),   # push left-below to avoid Holmes
        "Sharkey":   (  40,  30),   # far-right dot — label below-right
        "Issaquena": (  40,  10),   # isolated right — label right
        "Quitman":   ( -70, -25),   # push left-above
        "Madison":   (  35,  15),
        "DeSoto":    (  35, -20),
        "Rankin":    ( -70,  20),
    }
    for county, (ax, ay) in label_offsets.items():
        row = df[df.county_name == county]
        if row.empty:
            continue
        row = row.iloc[0]
        fig.add_annotation(
            x=row.svi_overall, y=row.diabetes_pct,
            text=f"<b>{row.county_name}</b>",
            showarrow=True, arrowhead=2, arrowsize=1,
            arrowwidth=1.2, arrowcolor="#555",
            ax=ax, ay=ay,
            font=dict(size=9, color="#222"),
            bgcolor="rgba(255,255,255,0.8)",
            bordercolor="#aaa", borderwidth=0.5,
        )

    # Median lines
    fig.add_shape(type="line", x0=svi_mid, x1=svi_mid,
                  y0=df.diabetes_pct.min()-0.5, y1=df.diabetes_pct.max()+0.5,
                  line=dict(color="#aaa", width=1, dash="dot"))
    fig.add_shape(type="line", x0=df.svi_overall.min()-0.01, x1=df.svi_overall.max()+0.01,
                  y0=diab_mid, y1=diab_mid,
                  line=dict(color="#aaa", width=1, dash="dot"))

    fig.update_layout(
        title=dict(
            text="<b>Social Vulnerability vs Diabetes Prevalence</b><br>"
                 "<sup>Mississippi Counties — bubble size ∝ population | colored by K-Means cluster | dashed = OLS fit</sup>",
            font=dict(size=15),
        ),
        xaxis=dict(title="Social Vulnerability Index (Overall Percentile)", gridcolor="#eee"),
        yaxis=dict(title="Diabetes Prevalence (%)", gridcolor="#eee"),
        legend=dict(font=dict(size=11), bordercolor="#ddd", borderwidth=1),
        template=T,
        height=580,
    )
    out = os.path.join(VIZ, "03_scatter_annotated.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1050, height=620, scale=2)
    print(f"  Saved: {out}")


# ── Chart 10 improvement: PCA with better colors + county labels ──────────────
def chart_pca_improved():
    from sklearn.preprocessing import StandardScaler
    from sklearn.decomposition import PCA

    df = pd.read_csv(os.path.join(PROC, "county_clusters.csv"))
    features = ["diabetes_pct","obesity_pct","hypertension_pct",
                 "mental_health_pct","phys_inactivity_pct",
                 "svi_overall","poverty_pct","uninsured_pct"]
    df_clean = df.dropna(subset=features)
    X = StandardScaler().fit_transform(df_clean[features])
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(X)
    df_clean = df_clean.copy()
    df_clean["PC1"] = coords[:, 0]
    df_clean["PC2"] = coords[:, 1]
    var = pca.explained_variance_ratio_

    fig = go.Figure()
    for cluster, color in CLUSTER_COLORS.items():
        sub = df_clean[df_clean.cluster == cluster]
        if sub.empty:
            continue
        fig.add_trace(go.Scatter(
            x=sub.PC1, y=sub.PC2,
            mode="markers",
            name=cluster,
            marker=dict(
                color=color,
                size=sub.total_pop.fillna(1) / sub.total_pop.max() * 28 + 8,
                opacity=0.85,
                line=dict(color="white", width=1.5),
            ),
            text=sub.county_name,
            customdata=sub[["diabetes_pct","svi_overall"]].values,
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Diabetes: %{customdata[0]:.1f}%<br>"
                "SVI: %{customdata[1]:.3f}<extra></extra>"
            ),
        ))

    # Label the extreme counties
    extremes = df_clean.nlargest(3, "PC1")[["county_name","PC1","PC2"]]
    extremes2 = df_clean.nsmallest(3, "PC1")[["county_name","PC1","PC2"]]
    for _, row in pd.concat([extremes, extremes2]).iterrows():
        fig.add_annotation(x=row.PC1, y=row.PC2, text=f"  {row.county_name}",
                           showarrow=False, font=dict(size=9, color="#555"),
                           xanchor="left")

    # Direction arrows for key features (simplified loadings)
    components = pca.components_
    feature_labels_short = ["Diab","Obes","HTN","MH","Inact","SVI","Pov","Uninsu"]
    scale = 2.5
    for i, label in enumerate(feature_labels_short):
        x_load = components[0, i] * scale
        y_load = components[1, i] * scale
        if abs(x_load) > 1.0 or abs(y_load) > 1.0:
            fig.add_annotation(
                x=x_load, y=y_load, ax=0, ay=0,
                xref="x", yref="y", axref="x", ayref="y",
                text=f"<i>{label}</i>",
                showarrow=True, arrowhead=2, arrowsize=1,
                arrowwidth=1.5, arrowcolor="#999",
                font=dict(size=9, color="#555"),
            )

    fig.update_layout(
        title=dict(
            text=f"<b>County Clusters in PCA Space</b><br>"
                 f"<sup>PC1 explains {var[0]*100:.1f}% variance · PC2 explains {var[1]*100:.1f}% · "
                 f"bubble size ∝ population · arrows = feature loadings</sup>",
            font=dict(size=14),
        ),
        xaxis=dict(title=f"PC1 ({var[0]*100:.1f}% variance)", gridcolor="#eee", zeroline=True, zerolinecolor="#ccc"),
        yaxis=dict(title=f"PC2 ({var[1]*100:.1f}% variance)", gridcolor="#eee", zeroline=True, zerolinecolor="#ccc"),
        legend=dict(font=dict(size=11), bordercolor="#ddd", borderwidth=1),
        template=T,
        height=580,
    )
    out = os.path.join(VIZ, "10_pca_improved.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1000, height=620, scale=2)
    print(f"  Saved: {out}")


def main():
    print("Generating improved visualizations...")
    chart_lollipop()
    chart_radar()
    chart_heatmap_zscore()
    chart_scatter_annotated()
    chart_pca_improved()
    print("\nAll improved charts saved.")


if __name__ == "__main__":
    main()
