#!/usr/bin/env python3
"""
06_annual_estimate.py
Full-year estimate of PKW + HDV oil displacement for the kachel year.

Output: data/transport/ev_transport_annual_estimate.csv
"""

import calendar
import pandas as pd
import yaml
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent.parent
PARAMS = ROOT / "config" / "ev_parameters.yaml"
OUT    = ROOT / "data" / "transport" / "ev_transport_annual_estimate.csv"

FUEL_MB_TARGET  = 309.0
CRUDE_MB_TARGET = 297.0
TOLERANCE       = 0.03


def days_in_quarter(quarter: str, year: int) -> int:
    q = quarter.split("-")[1]
    if q == "Q1":
        return 31 + (29 if calendar.isleap(year) else 28) + 31
    if q == "Q2":
        return 30 + 31 + 30
    if q == "Q3":
        return 31 + 31 + 30
    return 31 + 30 + 31


def main() -> None:
    with open(PARAMS) as f:
        p = yaml.safe_load(f)
    kachel_year = int(p["annual_estimate"]["year"])
    cpf     = float(p["constants"]["crude_per_fuel_bbl"])
    cpf_low = float(p["constants"]["crude_per_fuel_bbl_low"])
    cpf_hi  = float(p["constants"]["crude_per_fuel_bbl_high"])

    pkw_path = ROOT / "data" / "transport" / p["output_files"]["pkw_fuel_savings"]
    hdv_path = ROOT / "data" / "transport" / "ev_hdv_fuel_savings.csv"

    pkw = pd.read_csv(pkw_path)
    hdv = pd.read_csv(hdv_path)

    pkw_yr = pkw[pkw["period"].str.startswith(str(kachel_year))].copy()
    if pkw_yr.empty:
        print(f"FEHLER: Keine PKW-Daten fuer {kachel_year}")
        sys.exit(1)
    pkw_mb = float(pkw_yr["fuel_b_month"].sum())

    pkw_hist = pkw_yr[pkw_yr["type"] == "historical"]
    pkw_actual_until = pkw_hist["period"].iloc[-1] if not pkw_hist.empty else "n/a"

    hdv_yr = hdv[hdv["quarter"].str.startswith(str(kachel_year))].copy()
    if hdv_yr.empty:
        print(f"FEHLER: Keine HDV-Daten fuer {kachel_year}")
        sys.exit(1)

    hdv_bbl = 0.0
    for _, row in hdv_yr.iterrows():
        d = days_in_quarter(row["quarter"], kachel_year)
        hdv_bbl += float(row["diesel_total_b_d"]) * d
    hdv_mb = hdv_bbl / 1e6

    hdv_hist = hdv_yr[hdv_yr["type"] == "historical"]
    hdv_actual_until = hdv_hist["quarter"].iloc[-1] if not hdv_hist.empty else "n/a"

    fuel_sum   = pkw_mb + hdv_mb
    crude_sum  = fuel_sum * cpf
    fuel_mb    = round(fuel_sum,          2)
    fuel_mb_d  = round(fuel_sum / 365,    3)
    crude_mb   = round(crude_sum,         2)
    crude_mb_d = round(crude_sum / 365,   3)
    crude_low  = round(fuel_sum * cpf_low, 2)
    crude_hi   = round(fuel_sum * cpf_hi,  2)

    df_out = pd.DataFrame([{
        "year":             kachel_year,
        "pkw_mb":           round(pkw_mb,  2),
        "hdv_mb":           round(hdv_mb,  2),
        "fuel_mb":          fuel_mb,
        "fuel_mb_d":        fuel_mb_d,
        "crude_mb":         crude_mb,
        "crude_mb_d":       crude_mb_d,
        "crude_mb_low":     crude_low,
        "crude_mb_high":    crude_hi,
        "pkw_actual_until": pkw_actual_until,
        "hdv_actual_until": hdv_actual_until,
    }])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df_out.to_csv(OUT, index=False)

    all_ok = True
    print(f"06_annual_estimate — Kachel {kachel_year}")
    print(f"  PKW: {pkw_mb:.2f} Mio. bbl  (actual to {pkw_actual_until})")
    print(f"  HDV: {hdv_mb:.2f} Mio. bbl  (actual to {hdv_actual_until})")
    print(f"  fuel_mb={fuel_mb:.2f}  crude_mb={crude_mb:.2f}  fuel_mb_d={fuel_mb_d:.3f}  crude_mb_d={crude_mb_d:.3f}")
    for label, val, target in [("fuel_mb", fuel_mb, FUEL_MB_TARGET), ("crude_mb", crude_mb, CRUDE_MB_TARGET)]:
        ok = abs(val - target) / target <= TOLERANCE
        print(f"  {label}={val:.2f}  (Ziel ~{target:.0f} +-3%) {'OK' if ok else 'ABWEICHUNG'}")
        if not ok:
            all_ok = False
    print(f"  Gespeichert: {OUT}")
    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
