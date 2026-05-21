#!/usr/bin/env python3.11
"""
Step 7b — Clean and load HRSA HPSA data into DB, joined to county FIPS.
"""
import sqlite3, os, pandas as pd, numpy as np

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
RAW  = os.path.join(BASE, "data", "raw")
PROC = os.path.join(BASE, "data", "processed")


def main():
    conn = sqlite3.connect(DB)

    # Load counties for FIPS lookup
    counties = pd.read_sql("SELECT fips, county_name FROM counties", conn)

    # Load HRSA raw
    df = pd.read_csv(os.path.join(RAW, "hrsa_hpsa.csv"), low_memory=False)
    df_ms = df[df["Primary State Abbreviation"].str.strip() == "MS"].copy()

    # Keep only active designations (not withdrawn)
    df_ms = df_ms[df_ms["HPSA Status"] == "Designated"].copy()
    print(f"  Active MS HPSAs: {len(df_ms)}")

    # Extract county name from "Adams County, MS" format
    df_ms["county_clean"] = (
        df_ms["Common County Name"]
        .str.replace(r",\s*MS$", "", regex=True)
        .str.replace(r"\s+County$", "", regex=True, flags=0)
        .str.strip()
    )

    # Build county-level aggregate by discipline
    pc = df_ms[df_ms["HPSA Discipline Class"] == "Primary Care"]
    mh = df_ms[df_ms["HPSA Discipline Class"] == "Mental Health"]
    dent = df_ms[df_ms["HPSA Discipline Class"] == "Dental Health"]

    def agg_by_county(subset, prefix):
        if subset.empty:
            return pd.DataFrame(columns=["county_clean"])
        a = subset.groupby("county_clean").agg(
            count=("HPSA Score", "count"),
            avg_score=("HPSA Score", "mean"),
            max_score=("HPSA Score", "max"),
            total_fte=("HPSA FTE", "sum"),
        ).reset_index()
        a.columns = ["county_clean"] + [f"{prefix}_{c}" for c in ["hpsa_count","avg_score","max_score","fte"]]
        return a

    pc_agg   = agg_by_county(pc,   "pc")
    mh_agg   = agg_by_county(mh,   "mh")
    dent_agg = agg_by_county(dent, "dent")

    # Merge all disciplines
    merged = counties.copy()
    merged["county_clean"] = merged["county_name"].str.replace(r"\s+County$", "", regex=True).str.strip()

    for agg_df in [pc_agg, mh_agg, dent_agg]:
        if not agg_df.empty:
            merged = merged.merge(agg_df, on="county_clean", how="left")

    # Fill NaN shortage counts with 0 (no designated HPSA = no recorded shortage)
    for col in merged.columns:
        if "count" in col or "fte" in col:
            merged[col] = merged[col].fillna(0)

    # Composite shortage score: avg of max scores across disciplines (normalized 0-25)
    score_cols = [c for c in merged.columns if "max_score" in c]
    if score_cols:
        merged["composite_shortage_score"] = merged[score_cols].mean(axis=1).fillna(0)
        merged["shortage_tier"] = pd.cut(
            merged["composite_shortage_score"],
            bins=[-1, 0, 10, 18, 26],
            labels=["No Designated Shortage", "Low Shortage", "Moderate Shortage", "Severe Shortage"]
        ).astype(str)
    else:
        merged["composite_shortage_score"] = 0
        merged["shortage_tier"] = "Unknown"

    # Save processed
    merged.to_csv(os.path.join(PROC, "hrsa_county.csv"), index=False)
    print(f"  County HRSA table: {len(merged)} rows")
    show_cols = ["county_name"] + [c for c in ["pc_hpsa_count","pc_avg_score","mh_hpsa_count","composite_shortage_score","shortage_tier"] if c in merged.columns]
    print(merged[show_cols].head(10).to_string())

    # Load to DB
    conn.execute("DROP TABLE IF EXISTS shortage_areas")
    conn.execute("""
        CREATE TABLE shortage_areas (
            fips                     TEXT PRIMARY KEY,
            pc_hpsa_count            REAL,
            pc_avg_score             REAL,
            pc_max_score             REAL,
            pc_fte                   REAL,
            mh_hpsa_count            REAL,
            mh_avg_score             REAL,
            mh_max_score             REAL,
            mh_fte                   REAL,
            dent_hpsa_count          REAL,
            dent_avg_score           REAL,
            dent_max_score           REAL,
            dent_fte                 REAL,
            composite_shortage_score REAL,
            shortage_tier            TEXT,
            FOREIGN KEY (fips) REFERENCES counties(fips)
        )
    """)

    db_cols = ["fips","pc_hpsa_count","pc_avg_score","pc_max_score","pc_fte",
               "mh_hpsa_count","mh_avg_score","mh_max_score","mh_fte",
               "dent_hpsa_count","dent_avg_score","dent_max_score","dent_fte",
               "composite_shortage_score","shortage_tier"]
    keep = [c for c in db_cols if c in merged.columns]
    merged[keep].to_sql("shortage_areas", conn, if_exists="replace", index=False)
    print(f"  Loaded shortage_areas table to DB")

    # Quick validation query
    result = pd.read_sql("""
        SELECT c.county_name, sa.pc_hpsa_count, sa.pc_max_score,
               sa.composite_shortage_score, sa.shortage_tier
        FROM shortage_areas sa
        JOIN counties c USING(fips)
        WHERE sa.composite_shortage_score > 0
        ORDER BY sa.composite_shortage_score DESC
        LIMIT 10
    """, conn)
    print("\n  Top 10 counties by composite shortage score:")
    print(result.to_string(index=False))

    conn.commit()
    conn.close()


if __name__ == "__main__":
    main()
