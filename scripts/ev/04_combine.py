"""
04_combine.py
Combines PKW fuel savings (monthly) with HDV displacement (quarterly)
into a single quarterly transport output.

Input:  data/transport/ev_fuel_savings_pkw.csv
        data/transport/ev_hdv_fuel_savings.csv
        config/ev_parameters.yaml
Output: data/transport/ev_transport_combined_quarterly.csv
"""

import pandas as pd
import yaml
import sys
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent.parent
HDV_F   = ROOT / "data" / "transport" / "ev_hdv_fuel_savings.csv"
PARAMS  = ROOT / "config" / "ev_parameters.yaml"
OUT     = ROOT / "data" / "transport" / "ev_transport_combined_quarterly.csv"

with open(PARAMS) as _f:
    _p = yaml.safe_load(_f)
PKW_F = ROOT / "data" / "transport" / _p["output_files"]["pkw_fuel_savings"]

CHECK_Q  = "2026-Q2"
TARGETS  = {"pkw_benzin_b_d": 518_000, "total_fuel_b_d": 802_000}
TOLERANCE = 0.03


def month_to_quarter(period: str) -> str:
    year, month = period.split("-")
    q = (int(month) - 1) // 3 + 1
    return f"{year}-Q{q}"


def main() -> None:
    pkw = pd.read_csv(PKW_F)
    pkw = pkw[pkw["type"] == "historical"].copy()
    pkw["quarter"] = pkw["period"].apply(month_to_quarter)
    pkw["benzin_b_d"] = pkw["fuel_bpd"]

    pkw_q = pkw.groupby("quarter").agg(
        pkw_benzin_b_d  = ("benzin_b_d",   "mean"),
        pkw_pe_saved_twh= ("pe_saved_twh", "sum"),
        pkw_pe_added_twh= ("pe_added_twh", "sum"),
    ).reset_index()

    hdv = pd.read_csv(HDV_F)
    hdv = hdv[hdv["type"] == "historical"].copy()
    hdv = hdv.rename(columns={
        "diesel_heavy_b_d":  "heavy_diesel_b_d",
        "diesel_medium_b_d": "medium_diesel_b_d",
        "diesel_total_b_d":  "hdv_diesel_b_d",
    })

    combined = pd.merge(pkw_q, hdv, on="quarter", how="inner")
    combined = combined.sort_values("quarter").reset_index(drop=True)

    combined["total_fuel_b_d"]     = combined["pkw_benzin_b_d"] + combined["hdv_diesel_b_d"]
    combined["total_pe_saved_twh"] = combined["pkw_pe_saved_twh"] + combined["pe_saved_twh"]
    combined["total_pe_added_twh"] = combined["pkw_pe_added_twh"] + combined["pe_added_twh"]
    combined["total_pe_net_twh"]   = combined["total_pe_saved_twh"] - combined["total_pe_added_twh"]

    cols = [
        "quarter",
        "pkw_benzin_b_d",
        "heavy_diesel_b_d", "medium_diesel_b_d", "hdv_diesel_b_d",
        "total_fuel_b_d",
        "heavy_delta1_b_d", "heavy_sens_b_d",
        "total_pe_saved_twh", "total_pe_added_twh", "total_pe_net_twh",
    ]
    combined[cols] = combined[cols].round({"pkw_benzin_b_d": 0, "heavy_diesel_b_d": 0,
                                            "medium_diesel_b_d": 0, "hdv_diesel_b_d": 0,
                                            "total_fuel_b_d": 0, "heavy_delta1_b_d": 0,
                                            "heavy_sens_b_d": 0, "total_pe_saved_twh": 3,
                                            "total_pe_added_twh": 3, "total_pe_net_twh": 3})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    combined[cols].to_csv(OUT, index=False)

    row = combined[combined["quarter"] == CHECK_Q]
    if row.empty:
        print(f"FEHLER: {CHECK_Q} nicht gefunden")
        sys.exit(1)

    first_q = combined["quarter"].iloc[0]
    last_q  = combined["quarter"].iloc[-1]
    print(f"OK — {len(combined)} Quartale gespeichert: {first_q} bis {last_q}")

    all_ok = True
    for col, target in TARGETS.items():
        val = int(row[col].iloc[0])
        ok  = abs(val - target) / target <= TOLERANCE
        print(f"     {CHECK_Q} {col}={val:,}  (Ziel ~{target:,}) {'✓' if ok else '⚠ ABWEICHUNG'}")
        if not ok:
            all_ok = False

    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
