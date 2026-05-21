#!/usr/bin/env python3.11
"""
Step 1 — Fetch CDC PLACES and CDC SVI data for Mississippi counties.
"""
import requests
import pandas as pd
import os, time

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
os.makedirs(RAW, exist_ok=True)


# ── CDC PLACES ─────────────────────────────────────────────────────────────
def fetch_places():
    print("Fetching CDC PLACES 2024 (Mississippi county-level)...")
    url = "https://data.cdc.gov/resource/swc5-untb.json"
    records, offset, limit = [], 0, 10000
    while True:
        params = {
            "$where": "stateabbr='MS' AND data_value_type='Age-adjusted prevalence'",
            "$limit": limit,
            "$offset": offset,
        }
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        records.extend(batch)
        offset += limit
        if len(batch) < limit:
            break
        time.sleep(0.3)

    df = pd.DataFrame(records)
    out = os.path.join(RAW, "places_ms.csv")
    df.to_csv(out, index=False)
    print(f"  Saved {len(df)} rows → {out}")
    return df


# ── CDC SVI ─────────────────────────────────────────────────────────────────
SVI_URLS = [
    "https://svi.cdc.gov/Documents/Data/2022_SVI_Data/CSV/States/SVI_2022_US_MS_county.csv",
    "https://svi.cdc.gov/Documents/Data/2022/csv/states/Mississippi.csv",
    "https://www.atsdr.cdc.gov/placeandhealth/svi/documentation/csv/SVI2022Documentation_07272023.csv",
]

def fetch_svi():
    print("Fetching CDC SVI 2022 (Mississippi)...")
    for url in SVI_URLS:
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000:
                out = os.path.join(RAW, "svi_ms.csv")
                with open(out, "wb") as f:
                    f.write(r.content)
                df = pd.read_csv(out)
                print(f"  Saved {len(df)} rows → {out}")
                return df
        except Exception as e:
            print(f"  Skipped {url}: {e}")

    # Fallback: download national file and filter
    print("  Trying national SVI file (filtered to MS)...")
    national_url = "https://svi.cdc.gov/Documents/Data/2022_SVI_Data/CSV/SVI_2022_US_county.csv"
    try:
        r = requests.get(national_url, timeout=120)
        if r.status_code == 200:
            from io import StringIO
            df = pd.read_csv(StringIO(r.text))
            df_ms = df[df["STATE"] == "MISSISSIPPI"].copy()
            out = os.path.join(RAW, "svi_ms.csv")
            df_ms.to_csv(out, index=False)
            print(f"  Filtered national SVI → {len(df_ms)} MS counties → {out}")
            return df_ms
    except Exception as e:
        print(f"  National SVI also failed: {e}")

    print("  WARNING: SVI data unavailable. Analysis will use PLACES only.")
    return None


if __name__ == "__main__":
    fetch_places()
    fetch_svi()
    print("\nData fetch complete.")
