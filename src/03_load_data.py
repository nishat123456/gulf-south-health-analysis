#!/usr/bin/env python3.11
"""
Step 3 — Clean and load CDC PLACES + SVI into SQLite.
"""
import sqlite3, os, pandas as pd, numpy as np

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
RAW  = os.path.join(BASE, "data", "raw")
PROC = os.path.join(BASE, "data", "processed")
os.makedirs(PROC, exist_ok=True)

MEASURES_OF_INTEREST = {
    "DIABETES", "OBESITY", "BPHIGH", "HIGHCHOL", "CHD", "STROKE",
    "COPD", "CASTHMA", "CANCER", "MHLTH", "CSMOKING", "LPA",
    "ACCESS2", "SLEEP", "CHECKUP", "DENTAL",
}

SVI_COLS = {
    "FIPS": "fips", "COUNTY": "county_name", "E_TOTPOP": "total_pop",
    "RPL_THEMES": "rpl_themes", "RPL_THEME1": "rpl_theme1",
    "RPL_THEME2": "rpl_theme2", "RPL_THEME3": "rpl_theme3",
    "RPL_THEME4": "rpl_theme4", "EP_POV150": "ep_pov150",
    "EP_UNEMP": "ep_unemp", "EP_NOHSDP": "ep_nohsdp",
    "EP_UNINSUR": "ep_uninsur", "EP_AGE65": "ep_age65",
    "EP_DISABL": "ep_disabl", "EP_MINRTY": "ep_minrty",
}


def zero_pad_fips(val):
    try:
        return str(int(float(val))).zfill(5)
    except Exception:
        return str(val).zfill(5)


def load_places(conn):
    path = os.path.join(RAW, "places_ms.csv")
    df = pd.read_csv(path, low_memory=False)
    print(f"  PLACES raw: {len(df)} rows, columns: {list(df.columns[:8])}")

    # Normalise column names (API returns lowercase)
    df.columns = [c.lower() for c in df.columns]
    col_map = {
        "locationid": "fips", "locationname": "county_name",
        "measureid": "measure_id", "measure": "measure",
        "category": "category", "data_value": "data_value",
        "low_confidence_limit": "low_ci",
        "high_confidence_limit": "high_ci",
        "totalpopulation": "total_pop", "year": "year",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    # Keep only measures of interest
    if "measure_id" in df.columns:
        df = df[df["measure_id"].str.upper().isin(MEASURES_OF_INTEREST)]

    df["fips"] = df["fips"].apply(zero_pad_fips)
    df["data_value"] = pd.to_numeric(df.get("data_value", pd.Series(dtype=float)), errors="coerce")
    df["low_ci"]     = pd.to_numeric(df.get("low_ci",    pd.Series(dtype=float)), errors="coerce")
    df["high_ci"]    = pd.to_numeric(df.get("high_ci",   pd.Series(dtype=float)), errors="coerce")
    df["total_pop"]  = pd.to_numeric(df.get("total_pop", pd.Series(dtype=float)), errors="coerce").fillna(0).astype(int)
    df["year"]       = pd.to_numeric(df.get("year",      pd.Series(dtype=float)), errors="coerce").fillna(2024).astype(int)

    df = df.dropna(subset=["data_value"])
    df.to_csv(os.path.join(PROC, "places_clean.csv"), index=False)

    # Populate counties table
    county_df = df[["fips", "county_name"]].drop_duplicates()
    for _, row in county_df.iterrows():
        conn.execute(
            "INSERT OR IGNORE INTO counties (fips, county_name) VALUES (?, ?)",
            (row["fips"], row.get("county_name", ""))
        )

    # Load health records
    keep = ["fips", "measure_id", "measure", "category", "data_value", "low_ci", "high_ci", "total_pop", "year"]
    keep = [c for c in keep if c in df.columns]
    df[keep].to_sql("places_health", conn, if_exists="replace", index=False)
    print(f"  Loaded {len(df)} PLACES rows into DB")


def load_svi(conn):
    path = os.path.join(RAW, "svi_ms.csv")
    if not os.path.exists(path):
        print("  SVI file not found — skipping")
        return

    df = pd.read_csv(path, low_memory=False)
    print(f"  SVI raw: {len(df)} rows")
    df.columns = [c.upper() for c in df.columns]

    # Replace sentinel -999 with NaN
    for col in df.select_dtypes(include=[np.number]).columns:
        df[col] = df[col].replace(-999, np.nan)

    # Derive county FIPS from tract FIPS (first 5 chars)
    df["COUNTY_FIPS"] = df["FIPS"].astype(str).str[:5].str.zfill(5)

    # Aggregate tract-level → county-level (pop-weighted for rates, mean for RPL)
    numeric_agg = {
        "E_TOTPOP":   "sum",
        "RPL_THEMES": "mean", "RPL_THEME1": "mean",
        "RPL_THEME2": "mean", "RPL_THEME3": "mean", "RPL_THEME4": "mean",
        "EP_POV150":  "mean", "EP_UNEMP":   "mean",
        "EP_NOHSDP":  "mean", "EP_UNINSUR":  "mean",
        "EP_AGE65":   "mean", "EP_DISABL":   "mean", "EP_MINRTY":  "mean",
    }
    existing = {k: v for k, v in numeric_agg.items() if k in df.columns}
    county_df = df.groupby(["COUNTY_FIPS", "COUNTY"]).agg(existing).reset_index()
    county_df.columns = [c.lower() for c in county_df.columns]
    county_df = county_df.rename(columns={
        "county_fips": "fips", "county": "county_name",
        "e_totpop": "total_pop", "rpl_themes": "rpl_themes",
        "rpl_theme1": "rpl_theme1", "rpl_theme2": "rpl_theme2",
        "rpl_theme3": "rpl_theme3", "rpl_theme4": "rpl_theme4",
        "ep_pov150": "ep_pov150", "ep_unemp": "ep_unemp",
        "ep_nohsdp": "ep_nohsdp", "ep_uninsur": "ep_uninsur",
        "ep_age65": "ep_age65", "ep_disabl": "ep_disabl",
        "ep_minrty": "ep_minrty",
    })

    print(f"  Aggregated to {len(county_df)} counties")

    # Clean county names (remove "County" duplicate suffix if present)
    county_df["county_name"] = county_df["county_name"].str.replace(r"\s+County$", "", regex=True).str.strip()

    # Ensure counties exist
    for _, row in county_df.iterrows():
        conn.execute(
            "INSERT OR IGNORE INTO counties (fips, county_name) VALUES (?, ?)",
            (row["fips"], row.get("county_name", ""))
        )

    # Save processed version
    county_df.to_csv(os.path.join(PROC, "svi_county.csv"), index=False)

    # Load SVI
    keep = [c for c in ["fips","county_name","total_pop","rpl_themes","rpl_theme1",
                         "rpl_theme2","rpl_theme3","rpl_theme4","ep_pov150","ep_unemp",
                         "ep_nohsdp","ep_uninsur","ep_age65","ep_disabl","ep_minrty"]
            if c in county_df.columns]
    county_df[keep].to_sql("svi", conn, if_exists="replace", index=False)
    print(f"  Loaded {len(county_df)} county-level SVI rows into DB")


def main():
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    print("Loading PLACES...")
    load_places(conn)
    print("Loading SVI...")
    load_svi(conn)
    conn.commit()
    conn.close()
    print("Data load complete.")


if __name__ == "__main__":
    main()
