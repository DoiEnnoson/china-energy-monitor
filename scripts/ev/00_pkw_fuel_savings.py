#!/usr/bin/env python3
"""
PKW fuel displacement model — Konzept v8, Parameter P1–P4.
Alle Parameter aus config/ev_parameters.yaml.

Input:  data/transport/china_car_sales_retail.csv
Output: data/transport/ev_fuel_savings_pkw.csv
"""

import math
import calendar
from pathlib import Path
import yaml
import pandas as pd

ROOT   = Path(__file__).resolve().parent.parent.parent
PARAMS = ROOT / "config" / "ev_parameters.yaml"
START  = "2016-11"


def load_params():
    with open(PARAMS) as f:
        p = yaml.safe_load(f)
    pkw = p["pkw"]
    gf  = {int(k): float(v) for k, v in p["grid_factor"].items()}
    return dict(
        KM        = float(pkw["km_year"]),
        UF        = float(pkw["uf"]),
        DELTA     = float(pkw["delta"]),
        F_ICE     = float(pkw["f_ice_l_100km"]),
        E_BEV     = float(pkw["e_bev_kwh_100km"]),
        LHV_B     = float(pkw["lhv_petrol_kwh_l"]),
        WTT_B     = float(pkw["wtt_petrol"]),
        WK        = float(pkw["weibull_k"]),
        WL        = float(pkw["weibull_lambda"]),
        L_PER_BBL = float(p["constants"]["litres_per_barrel"]),
        GF        = gf,
        PKW_SALES = p["input_files"]["pkw_sales"],
        PKW_OUT   = p["output_files"]["pkw_fuel_savings"],
    )


def weibull_survival(age_yr, k, lam):
    return math.exp(-((age_yr / lam) ** k))


def grid_factor(year, gf):
    keys = sorted(gf)
    if year <= keys[0]:  return gf[keys[0]]
    if year >= keys[-1]: return gf[keys[-1]]
    for i in range(len(keys) - 1):
        y0, y1 = keys[i], keys[i + 1]
        if y0 <= year <= y1:
            t = (year - y0) / (y1 - y0)
            return gf[y0] + t * (gf[y1] - gf[y0])
    return gf[keys[-1]]


def pidx(period):
    return int(period[:4]) * 12 + int(period[5:7])


def main():
    with open(PARAMS) as _f:
        _p = yaml.safe_load(_f)
    cfg = load_params()
    kachel_year = int(_p["annual_estimate"]["year"])

    KM, UF, DELTA     = cfg["KM"], cfg["UF"], cfg["DELTA"]
    F_ICE, E_BEV      = cfg["F_ICE"], cfg["E_BEV"]
    LHV_B, WTT_B      = cfg["LHV_B"], cfg["WTT_B"]
    WK, WL            = cfg["WK"], cfg["WL"]
    L_PER_BBL         = cfg["L_PER_BBL"]
    GF                = cfg["GF"]

    sales_path = ROOT / "data" / "transport" / cfg["PKW_SALES"]
    df = pd.read_csv(sales_path, dtype=str)
    df = (df[(df["time_interval"] == "monthly") & (df["period"] >= START)]
            .sort_values("period").reset_index(drop=True))

    def to_num(col):
        return pd.to_numeric(df[col], errors="coerce").fillna(0.0).tolist()

    hist_periods = df["period"].tolist()
    bev_sales    = to_num("BEV")
    phev_sales   = to_num("PHEV")
    erev_sales   = to_num("EREV")

    s_idx      = pidx(START)
    sales_bev  = {pidx(p): v for p, v in zip(hist_periods, bev_sales)}
    sales_phev = {pidx(p): v for p, v in zip(hist_periods, phev_sales)}
    sales_erev = {pidx(p): v for p, v in zip(hist_periods, erev_sales)}

    all_periods = list(hist_periods)
    type_map    = {p_: "historical" for p_ in hist_periods}
    target_end  = f"{kachel_year}-12"
    if hist_periods[-1] < target_end:
        last_bev  = bev_sales[-1]
        last_phev = phev_sales[-1]
        last_erev = erev_sales[-1]
        yr = int(hist_periods[-1][:4])
        mo = int(hist_periods[-1][5:7])
        while True:
            mo += 1
            if mo > 12:
                mo = 1
                yr += 1
            next_p = f"{yr}-{mo:02d}"
            t = pidx(next_p)
            sales_bev[t]  = last_bev
            sales_phev[t] = last_phev
            sales_erev[t] = last_erev
            all_periods.append(next_p)
            type_map[next_p] = "projected"
            if next_p >= target_end:
                break

    rows = []
    for period_t in all_periods:
        t  = pidx(period_t)
        yr = int(period_t[:4])
        mo = int(period_t[5:7])
        d  = calendar.monthrange(yr, mo)[1]

        fleet_bev = fleet_phev = fleet_erev = 0.0
        for x in range(s_idx, t + 1):
            age = (t - x) / 12.0
            s   = weibull_survival(age, WK, WL)
            fleet_bev  += sales_bev.get(x, 0.0)  * s
            fleet_phev += sales_phev.get(x, 0.0) * s
            fleet_erev += sales_erev.get(x, 0.0) * s

        f_elec   = fleet_bev + (fleet_phev + fleet_erev) * UF
        f_disp   = f_elec * DELTA
        fuel_bpd = f_disp * (KM / 365) * (F_ICE / 100) / L_PER_BBL
        fuel_l_m = fuel_bpd * L_PER_BBL * d
        fuel_bm  = fuel_bpd * d / 1e6

        pe_saved = fuel_l_m * LHV_B * WTT_B
        elec_kwh = f_elec * (KM / 365) * d * (E_BEV / 100)
        pe_added = elec_kwh * grid_factor(yr, GF)
        pe_net   = pe_saved - pe_added

        rows.append({
            "period":       period_t,
            "type":         type_map[period_t],
            "fuel_bpd":     round(fuel_bpd, 1),
            "fuel_b_month": round(fuel_bm, 3),
            "pe_saved_twh": round(pe_saved / 1e9, 2),
            "pe_added_twh": round(pe_added / 1e9, 2),
            "pe_net_twh":   round(pe_net   / 1e9, 2),
        })

    result = pd.DataFrame(rows)
    out = ROOT / "data" / "transport" / cfg["PKW_OUT"]
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False)

    n_hist = sum(1 for r in rows if r["type"] == "historical")
    n_proj = len(rows) - n_hist
    print(f"PKW v8 — {n_hist} historische + {n_proj} projizierte Monate, letzter: {result['period'].iloc[-1]}")
    print(f"  Gespeichert: {out}")


if __name__ == "__main__":
    main()
