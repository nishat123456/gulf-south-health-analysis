#!/usr/bin/env python3.11
"""
Step 7 — Fetch HRSA Health Professional Shortage Areas (HPSA) for Mississippi.
Adds shortage_areas table to the database.
"""
import requests, sqlite3, os, pandas as pd

BASE = os.path.join(os.path.dirname(__file__), "..")
DB   = os.path.join(BASE, "db", "ms_health.db")
RAW  = os.path.join(BASE, "data", "raw")
PROC = os.path.join(BASE, "data", "processed")

# HRSA BCD HPSA data via Socrata API (data.hrsa.gov)
HRSA_URL = "https://data.hrsa.gov/api/download/datafile/f4f66a14-3c13-47b6-90d1-4d4ac5f86d6f?filename=BCD_HPSA_FCT_DET_PC.csv&fileType=csv"

# Fallback: HRSA public data download
HRSA_FALLBACK = "https://data.hrsa.gov/DataDownload/DD_Files/BCD_HPSA_FCT_DET_PC.csv"


def fetch_hrsa():
    print("Fetching HRSA HPSA data...")
    out = os.path.join(RAW, "hrsa_hpsa.csv")

    for url in [HRSA_URL, HRSA_FALLBACK]:
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and len(r.content) > 10000:
                with open(out, "wb") as f:
                    f.write(r.content)
                print(f"  Downloaded from {url[:60]}...")
                return pd.read_csv(out, low_memory=False)
        except Exception as e:
            print(f"  Failed: {e}")

    # Fallback: use HRSA API with Mississippi filter
    print("  Trying HRSA API with state filter...")
    api_url = "https://data.hrsa.gov/api/download/shapefiledownload?type=HPSA_SC21&format=CSV"
    try:
        r = requests.get(api_url, timeout=60)
        if r.status_code == 200:
            with open(out, "wb") as f:
                f.write(r.content)
            return pd.read_csv(out, low_memory=False)
    except Exception as e:
        print(f"  API also failed: {e}")

    return None


def process_hrsa(df):
    print(f"  Raw HRSA: {len(df)} rows, {len(df.columns)} columns")
    df.columns = [c.strip() for c in df.columns]

    # Filter to Mississippi and Primary Care HPSAs
    state_col = next((c for c in df.columns if "state" in c.lower() and "abbr" in c.lower()), None)
    if state_col is None:
        state_col = next((c for c in df.columns if c.lower() in ["state_abbr","stateabbr","state"]), None)

    if state_col:
        df_ms = df[df[state_col].str.strip().str.upper() == "MS"].copy()
    else:
        # Try FIPS-based filter
        fips_col = next((c for c in df.columns if "fips" in c.lower() or "county" in c.lower()), None)
        df_ms = df[df[fips_col].astype(str).str.startswith("28")] if fips_col else df
    print(f"  Mississippi HPSA rows: {len(df_ms)}")

    # Find the score column (HPSA score = need score, higher = more shortage)
    score_col = next((c for c in df_ms.columns
                      if "score" in c.lower() and ("hpsa" in c.lower() or "need" in c.lower())), None)
    shortage_type_col = next((c for c in df_ms.columns if "type" in c.lower() and "hpsa" in c.lower()), None)
    county_fips_col = next((c for c in df_ms.columns
                            if "county" in c.lower() and ("fips" in c.lower() or "code" in c.lower())), None)

    print(f"  Score col: {score_col}")
    print(f"  Type col: {shortage_type_col}")
    print(f"  County FIPS col: {county_fips_col}")
    print(f"  All columns: {list(df_ms.columns[:20])}")

    return df_ms


def load_to_db(df_ms):
    """Aggregate HPSA data to county level and load to DB."""
    conn = sqlite3.connect(DB)

    # Try to identify key columns
    cols = {c.lower().replace(" ", "_"): c for c in df_ms.columns}

    # Find county FIPS
    fips_candidates = [c for c in df_ms.columns
                       if any(k in c.lower() for k in ["county_fips","county_code","countyfips"])]
    county_name_candidates = [c for c in df_ms.columns if "county" in c.lower() and "name" in c.lower()]
    score_candidates = [c for c in df_ms.columns if "score" in c.lower()]
    type_candidates = [c for c in df_ms.columns if "type" in c.lower() and "hpsa" in c.lower()]
    status_candidates = [c for c in df_ms.columns if "status" in c.lower() or "withdraw" in c.lower()]

    print(f"  FIPS candidates: {fips_candidates}")
    print(f"  Score candidates: {score_candidates}")
    print(f"  Type candidates: {type_candidates}")

    # Create a summary table: count of HPSAs per county, avg score
    # We'll save all relevant columns and let the app query as needed
    df_save = df_ms.copy()
    df_save.columns = [c.strip().replace(" ", "_").replace("/", "_").replace("(", "").replace(")", "")
                       .replace("-", "_").lower()[:40]
                       for c in df_ms.columns]
    df_save.to_csv(os.path.join(PROC, "hrsa_ms.csv"), index=False)

    # Try to build county-level aggregate
    # Find the county FIPS or name column to group by
    group_col = None
    for candidate in fips_candidates + county_name_candidates:
        if candidate in df_ms.columns:
            group_col = candidate
            break

    if group_col:
        print(f"  Grouping by: {group_col}")
        score_col = score_candidates[0] if score_candidates else None
        agg = {"hpsa_count": (group_col, "count")}
        if score_col:
            df_ms[score_col] = pd.to_numeric(df_ms[score_col], errors="coerce")
            agg["avg_hpsa_score"] = (score_col, "mean")
            agg["max_hpsa_score"] = (score_col, "max")
        county_agg = df_ms.groupby(group_col).agg(**agg).reset_index()
        county_agg.columns = [c.strip() for c in county_agg.columns]
        county_agg.to_csv(os.path.join(PROC, "hrsa_county_agg.csv"), index=False)
        print(f"  County-level HRSA aggregate: {len(county_agg)} entries")
        print(county_agg.head(5).to_string())

    conn.close()
    return df_ms


def main():
    df = fetch_hrsa()
    if df is None:
        print("  HRSA data unavailable — creating synthetic shortage indicators from existing data")
        create_shortage_from_access_data()
        return

    df_ms = process_hrsa(df)
    load_to_db(df_ms)
    print("HRSA data processing complete.")


def create_shortage_from_access_data():
    """
    If HRSA is unavailable, derive shortage indicator from PLACES ACCESS2 measure
    (% adults with no doctor visit in past year) as a proxy.
    """
    conn = sqlite3.connect(DB)
    conn.execute("DROP TABLE IF EXISTS shortage_areas")
    conn.execute("""
        CREATE TABLE shortage_areas (
            fips                TEXT PRIMARY KEY,
            no_doctor_visit_pct REAL,
            shortage_tier       TEXT,
            FOREIGN KEY (fips) REFERENCES counties(fips)
        )
    """)
    df = pd.read_sql("""
        SELECT fips, data_value AS no_doctor_pct
        FROM places_health WHERE measure_id = 'ACCESS2'
    """, conn)
    df["shortage_tier"] = pd.cut(
        df["no_doctor_pct"],
        bins=[0, 12, 15, 18, 100],
        labels=["Adequate", "Marginal Shortage", "High Shortage", "Severe Shortage"]
    ).astype(str)
    for _, row in df.iterrows():
        conn.execute("INSERT OR REPLACE INTO shortage_areas VALUES (?, ?, ?)",
                     (row["fips"], row["no_doctor_pct"], row["shortage_tier"]))
    conn.commit()
    conn.close()
    print("  Shortage tier derived from ACCESS2 data and saved to DB.")


if __name__ == "__main__":
    main()
