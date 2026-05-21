#!/usr/bin/env python3.11
"""
Step 6 — K-Means clustering of Mississippi counties on health + vulnerability features.
Adds cluster assignments to the database and generates cluster profile visualizations.
"""
import sqlite3, os
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.decomposition import PCA
import plotly.express as px
import plotly.graph_objects as go
import json, urllib.request

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
VIZ  = os.path.join(BASE, "visualizations")
PROC = os.path.join(BASE, "data", "processed")

FEATURES = [
    "diabetes_pct", "obesity_pct", "hypertension_pct",
    "mental_health_pct", "phys_inactivity_pct",
    "svi_overall", "poverty_pct", "uninsured_pct",
]

CLUSTER_NAMES = {
    0: "Critical Need",
    1: "High Burden",
    2: "Moderate Burden",
    3: "Lower Burden",
}
CLUSTER_COLORS = {
    "Critical Need":    "#c0392b",
    "High Burden":      "#e67e22",
    "Moderate Burden":  "#f1c40f",
    "Lower Burden":     "#27ae60",
}


def load_features():
    conn = sqlite3.connect(DB)
    df = pd.read_sql("""
        SELECT
            c.fips, c.county_name,
            cb.diabetes_pct, cb.obesity_pct, cb.hypertension_pct,
            cb.mental_health_pct, cb.physical_inactivity_pct AS phys_inactivity_pct,
            cb.svi_overall, cb.poverty_pct, cb.uninsured_pct,
            cb.chronic_disease_avg, cb.no_doctor_access_pct,
            cb.total_pop
        FROM county_burden cb
        JOIN counties c USING(fips)
    """, conn)
    conn.close()
    return df


def find_optimal_k(X_scaled, k_range=range(2, 8)):
    inertias, silhouettes = [], []
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=42, n_init=20)
        labels = km.fit_predict(X_scaled)
        inertias.append(km.inertia_)
        silhouettes.append(silhouette_score(X_scaled, labels))
    return list(k_range), inertias, silhouettes


def name_clusters(df, cluster_col="cluster_raw"):
    """Sort clusters by chronic_disease_avg descending → assign names."""
    order = df.groupby(cluster_col)["chronic_disease_avg"].mean().sort_values(ascending=False)
    mapping = {old: CLUSTER_NAMES[i] for i, old in enumerate(order.index)}
    return df[cluster_col].map(mapping)


def run_clustering():
    df = load_features()
    feature_df = df[FEATURES].copy()

    # Drop rows missing any feature
    complete = feature_df.dropna()
    df_fit = df.loc[complete.index].copy()
    print(f"  Counties with complete features: {len(df_fit)} / {len(df)}")

    # Scale
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(complete)

    # Elbow + silhouette analysis
    ks, inertias, silhouettes = find_optimal_k(X_scaled)
    print("  Silhouette scores by k:")
    for k, s in zip(ks, silhouettes):
        print(f"    k={k}: {s:.4f}")

    best_k = ks[silhouettes.index(max(silhouettes))]
    print(f"  Best k by silhouette: {best_k} → using k=4 for interpretability")
    K = 4

    # Fit final model
    km = KMeans(n_clusters=K, random_state=42, n_init=50)
    df_fit["cluster_raw"] = km.fit_predict(X_scaled)
    sil = silhouette_score(X_scaled, df_fit["cluster_raw"])
    print(f"  Silhouette score (k=4): {sil:.4f}")

    # Name clusters by severity
    df_fit["cluster"] = name_clusters(df_fit)

    # Save to processed
    df_fit.to_csv(os.path.join(PROC, "county_clusters.csv"), index=False)

    # Write cluster assignments to DB
    conn = sqlite3.connect(DB)
    conn.execute("DROP TABLE IF EXISTS county_clusters")
    conn.execute("""
        CREATE TABLE county_clusters (
            fips    TEXT PRIMARY KEY,
            cluster TEXT NOT NULL,
            FOREIGN KEY (fips) REFERENCES counties(fips)
        )
    """)
    for _, row in df_fit.iterrows():
        conn.execute("INSERT INTO county_clusters VALUES (?, ?)",
                     (row["fips"], row["cluster"]))
    conn.commit()
    conn.close()
    print("  Cluster assignments saved to DB (county_clusters table)")

    return df_fit, X_scaled, scaler, km, sil


def plot_elbow(ks, inertias, silhouettes):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ks, y=inertias, mode="lines+markers",
                             name="Inertia", line=dict(color="#2e86c1", width=2)))
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(x=ks, y=silhouettes, mode="lines+markers",
                              name="Silhouette Score", line=dict(color="#e74c3c", width=2),
                              fill="tozeroy", fillcolor="rgba(231,76,60,0.1)"))
    fig2.update_layout(
        title="<b>Silhouette Score by Number of Clusters (k)</b><br>"
              "<sup>Higher = better-defined clusters</sup>",
        xaxis_title="k (number of clusters)",
        yaxis_title="Silhouette Score",
        template="plotly_white",
    )
    out = os.path.join(VIZ, "07_silhouette_elbow.html")
    fig2.write_html(out)
    fig2.write_image(out.replace(".html", ".png"), width=800, height=450, scale=2)
    print(f"  Saved: {out}")
    return ks, inertias, silhouettes


def plot_cluster_map(df_fit):
    geojson_path = os.path.join(BASE, "data", "raw", "us_counties.geojson")
    with open(geojson_path) as f:
        geojson = json.load(f)
    geojson["features"] = [feat for feat in geojson["features"]
                           if feat["id"].startswith("28")]

    color_map = CLUSTER_COLORS
    fig = px.choropleth(
        df_fit,
        geojson=geojson,
        locations="fips",
        color="cluster",
        color_discrete_map=color_map,
        hover_name="county_name",
        hover_data={
            "chronic_disease_avg": ":.2f",
            "diabetes_pct": ":.1f",
            "svi_overall": ":.3f",
            "cluster": True,
            "fips": False,
        },
        category_orders={"cluster": list(CLUSTER_NAMES.values())},
        labels={"chronic_disease_avg": "Avg Chronic Disease %",
                "diabetes_pct": "Diabetes %",
                "svi_overall": "SVI Overall"},
        title="<b>Mississippi County Health Risk Clusters</b><br>"
              "<sup>K-Means (k=4) on 8 health and vulnerability features — CDC PLACES 2024 + CDC SVI 2022</sup>",
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(template="plotly_white", margin={"r": 0, "t": 90, "l": 0, "b": 0},
                      legend_title="Cluster")
    out = os.path.join(VIZ, "08_cluster_map.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=700, scale=2)
    print(f"  Saved: {out}")


def plot_cluster_profiles(df_fit):
    profile_cols = ["diabetes_pct", "obesity_pct", "hypertension_pct",
                    "mental_health_pct", "phys_inactivity_pct",
                    "svi_overall", "poverty_pct", "uninsured_pct"]
    labels_map = {
        "diabetes_pct": "Diabetes %",
        "obesity_pct": "Obesity %",
        "hypertension_pct": "Hypertension %",
        "mental_health_pct": "Poor Mental Health %",
        "phys_inactivity_pct": "Physical Inactivity %",
        "svi_overall": "SVI (×100 for scale)",
        "poverty_pct": "Poverty Rate %",
        "uninsured_pct": "Uninsured %",
    }

    summary = df_fit.groupby("cluster")[profile_cols].mean().reset_index()
    # Scale SVI to percentage-like for visual comparability
    summary["svi_overall"] = summary["svi_overall"] * 100

    fig = go.Figure()
    order = list(CLUSTER_NAMES.values())
    for cluster in order:
        row = summary[summary["cluster"] == cluster].iloc[0]
        fig.add_trace(go.Bar(
            name=cluster,
            x=[labels_map[c] for c in profile_cols],
            y=[row[c] for c in profile_cols],
            marker_color=CLUSTER_COLORS[cluster],
        ))

    fig.update_layout(
        barmode="group",
        title="<b>Cluster Health Profiles — Mean Values per Cluster</b><br>"
              "<sup>All values in %; SVI scaled ×100 for comparability</sup>",
        xaxis_title="Health Measure",
        yaxis_title="Mean Value (%)",
        xaxis_tickangle=-30,
        template="plotly_white",
        legend_title="Cluster",
        height=550,
    )
    out = os.path.join(VIZ, "09_cluster_profiles.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=1100, height=600, scale=2)
    print(f"  Saved: {out}")


def plot_pca_scatter(df_fit, X_scaled):
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(X_scaled)
    df_pca = df_fit.copy()
    df_pca["PC1"] = coords[:, 0]
    df_pca["PC2"] = coords[:, 1]
    var = pca.explained_variance_ratio_

    fig = px.scatter(
        df_pca, x="PC1", y="PC2", color="cluster",
        color_discrete_map=CLUSTER_COLORS,
        hover_name="county_name",
        hover_data={"diabetes_pct": ":.1f", "svi_overall": ":.3f", "PC1": False, "PC2": False},
        size="total_pop",
        category_orders={"cluster": list(CLUSTER_NAMES.values())},
        title=f"<b>County Clusters in PCA Space</b><br>"
              f"<sup>PC1 explains {var[0]*100:.1f}% variance, PC2 explains {var[1]*100:.1f}% — "
              f"Bubble size = Population</sup>",
        labels={"PC1": f"PC1 ({var[0]*100:.1f}% variance)",
                "PC2": f"PC2 ({var[1]*100:.1f}% variance)"},
    )
    fig.update_layout(template="plotly_white", legend_title="Cluster")
    out = os.path.join(VIZ, "10_pca_scatter.html")
    fig.write_html(out)
    fig.write_image(out.replace(".html", ".png"), width=900, height=600, scale=2)
    print(f"  Saved: {out}")


def main():
    print("Running K-Means clustering...")
    df_fit, X_scaled, scaler, km, sil = run_clustering()

    # Cluster sizes
    print("\n  Cluster sizes:")
    print(df_fit["cluster"].value_counts().to_string())

    print("\n  Cluster means (key features):")
    print(df_fit.groupby("cluster")[["chronic_disease_avg","svi_overall","diabetes_pct","poverty_pct"]].mean().round(2).to_string())

    # Plots
    ks, inertias, silhouettes = find_optimal_k(X_scaled)
    plot_elbow(ks, inertias, silhouettes)
    plot_cluster_map(df_fit)
    plot_cluster_profiles(df_fit)
    plot_pca_scatter(df_fit, X_scaled)

    print(f"\nClustering complete. Silhouette score: {sil:.4f}")
    print("County cluster assignments stored in DB table: county_clusters")


if __name__ == "__main__":
    main()
