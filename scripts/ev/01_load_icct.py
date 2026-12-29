"""
01_load_icct.py
Loads the ICCT HDV zero-emission sales CSV, validates it, drops buses,
and writes a clean quarterly file for use by subsequent scripts.

Input:  data/transport/icct_raw/ICCT-regional-sales_China_2020-2026_abruf261224.csv
Output: data/transport/ev_icct_clean.csv
        columns: quarter, heavy, medium

Checks:
- Expected columns present
- No gaps in quarter sequence (Q1 2020 to last quarter)
- No negative or missing values
- Q2 2026: heavy == 96157, medium == 61817
"""

import pandas as pd
import yaml
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent.parent
PARAMS = ROOT / "config" / "ev_parameters.yaml"
OUT    = ROOT / "data" / "transport" / "ev_icct_clean.csv"

with open(PARAMS) as f:
    _p = yaml.safe_load(f)
RAW = ROOT / "data" / "transport" / "icct_raw" / _p["input_files"]["icct_sales"]

EXPECTED_COLS = {"Year", "Quarter", "Total ZE sales", "Buses", "Medium trucks", "Heavy trucks"}
CHECK_Q       = "2026-Q2"
CHECK_HEAVY   = 96157
CHECK_MEDIUM  = 61817


def quarter_key(year: int, q: str) -> str:
    return f"{year}-{q}"


def all_quarters(start_year: int, start_q: int, end_year: int, end_q: int) -> list:
    keys = []
    y, q = start_year, start_q
    while (y, q) <= (end_year, end_q):
        keys.append(f"{y}-Q{q}")
        q += 1
        if q > 4:
            q = 1
            y += 1
    return keys


def main() -> None:
    df = pd.read_csv(RAW, skiprows=2, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()

    missing = EXPECTED_COLS - set(df.columns)
    if missing:
        print(f"FEHLER: Spalten fehlen: {missing}")
        sys.exit(1)

    df["quarter"] = df.apply(lambda r: quarter_key(int(r["Year"]), r["Quarter"]), axis=1)
    df = df.rename(columns={"Heavy trucks": "heavy", "Medium trucks": "medium"})
    df = df[["quarter", "heavy", "medium"]].copy()

    if df[["heavy", "medium"]].isnull().any().any():
        print("FEHLER: Fehlende Werte in heavy oder medium")
        sys.exit(1)
    if (df[["heavy", "medium"]] < 0).any().any():
        print("FEHLER: Negative Werte in heavy oder medium")
        sys.exit(1)

    first_q = df["quarter"].iloc[0]
    last_q  = df["quarter"].iloc[-1]
    fy, fq  = int(first_q[:4]), int(first_q[-1])
    ly, lq  = int(last_q[:4]),  int(last_q[-1])
    expected = all_quarters(fy, fq, ly, lq)
    actual   = df["quarter"].tolist()
    if actual != expected:
        gaps = set(expected) - set(actual)
        print(f"FEHLER: Quartalslücken: {sorted(gaps)}")
        sys.exit(1)

    row = df[df["quarter"] == CHECK_Q]
    if row.empty:
        print(f"FEHLER: {CHECK_Q} nicht gefunden")
        sys.exit(1)
    h = int(row["heavy"].iloc[0])
    m = int(row["medium"].iloc[0])
    if h != CHECK_HEAVY or m != CHECK_MEDIUM:
        print(f"FEHLER Prüfwert {CHECK_Q}: heavy={h} (erwartet {CHECK_HEAVY}), medium={m} (erwartet {CHECK_MEDIUM})")
        sys.exit(1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"OK — {len(df)} Quartale gespeichert: {first_q} bis {last_q}")
    print(f"     Prüfwert {CHECK_Q}: heavy={h}, medium={m} ✓")


if __name__ == "__main__":
    main()
