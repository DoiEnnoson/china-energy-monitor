"""
03_hdv_displacement.py
Calculates quarterly HDV oil displacement and energy balance.

Input:  data/transport/ev_hdv_fleet_quarterly.csv
        config/ev_parameters.yaml
Output: data/transport/ev_hdv_fuel_savings.csv
"""

import pandas as pd
import yaml
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent.parent
FLEET  = ROOT / "data" / "transport" / "ev_hdv_fleet_quarterly.csv"
PARAMS = ROOT / "config" / "ev_parameters.yaml"
OUT    = ROOT / "data" / "transport" / "ev_hdv_fuel_savings.csv"

CHECK_Q  = "2026-Q2"
TARGETS  = {"diesel_heavy_b_d": 245_000, "diesel_medium_b_d": 39_000, "heavy_delta1_b_d": 314_000}
TOLERANCE = 0.03


def displacement_b_d(fleet, km_year, f_ice, delta, litres_per_barrel):
    return fleet * km_year * f_ice / 100 * delta / litres_per_barrel / 365


def get_grid_factor(year: int, gf_table: dict) -> float:
    if year in gf_table:
        return gf_table[year]
    years = sorted(gf_table.keys())
    if year < years[0]:
        return gf_table[years[0]]
    if year > years[-1]:
        return gf_table[years[-1]]
    for i in range(len(years) - 1):
        y0, y1 = years[i], years[i + 1]
        if y0 <= year <= y1:
            t = (year - y0) / (y1 - y0)
            return gf_table[y0] + t * (gf_table[y1] - gf_table[y0])


def main() -> None:
    df = pd.read_csv(FLEET)
    with open(PARAMS) as f:
        p = yaml.safe_load(f)

    h  = p["heavy"]
    m  = p["medium"]
    c  = p["constants"]
    gf = {int(k): v for k, v in p["grid_factor"].items()}

    records = []
    for _, row in df.iterrows():
        q        = row["quarter"]
        year     = int(q[:4])
        type_val = row.get("type", "historical")
        fh       = row["fleet_heavy"]
        fm       = row["fleet_medium"]
        gf_yr    = get_grid_factor(year, gf)

        d_heavy  = displacement_b_d(fh, h["km_year"], h["f_ice_l_100km"],    h["delta"], c["litres_per_barrel"])
        d_medium = displacement_b_d(fm, m["km_year"], m["f_ice_l_100km"],    m["delta"], c["litres_per_barrel"])
        d_h_d1   = displacement_b_d(fh, h["km_year"], h["f_ice_l_100km"],    1.0,        c["litres_per_barrel"])
        d_h_sens = displacement_b_d(fh, h["km_year"], h["f_ice_sensitivity"], h["delta"], c["litres_per_barrel"])

        qkm_h = h["km_year"] / 4
        qkm_m = m["km_year"] / 4

        diesel_litres_heavy  = fh * qkm_h * h["f_ice_l_100km"] / 100 * h["delta"]
        diesel_litres_medium = fm * qkm_m * m["f_ice_l_100km"] / 100 * m["delta"]
        pe_saved_twh = (diesel_litres_heavy + diesel_litres_medium) * c["lhv_diesel_kwh_l"] * c["wtt_diesel"] / 1e9

        elec_heavy_twh  = fh * qkm_h * h["kwh_100km"] / 100 * gf_yr / 1e9
        elec_medium_twh = fm * qkm_m * m["kwh_100km"] / 100 * gf_yr / 1e9
        pe_added_twh = elec_heavy_twh + elec_medium_twh

        records.append({
            "quarter":            q,
            "type":               type_val,
            "diesel_heavy_b_d":   round(d_heavy),
            "diesel_medium_b_d":  round(d_medium),
            "diesel_total_b_d":   round(d_heavy + d_medium),
            "heavy_delta1_b_d":   round(d_h_d1),
            "heavy_sens_b_d":     round(d_h_sens),
            "pe_saved_twh":       round(pe_saved_twh, 3),
            "pe_added_twh":       round(pe_added_twh, 3),
            "pe_net_twh":         round(pe_saved_twh - pe_added_twh, 3),
        })

    out = pd.DataFrame(records)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)

    row = out[out["quarter"] == CHECK_Q]
    if row.empty:
        print(f"FEHLER: {CHECK_Q} nicht gefunden")
        sys.exit(1)

    all_ok = True
    print(f"OK — {len(out)} Quartale gespeichert")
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
