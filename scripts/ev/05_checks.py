"""
05_checks.py
Runs the full pipeline (00 to 06) and validates all output files.

Hard checks (exit code 1):
  - all scripts run without error
  - all output files exist, are non-empty, have no negative values
  - annual kachel within sanity range 0.5–1.5 mb/d

Soft checks (warning only, exit code stays 0):
  - reference targets from development (Q2 2026, kachel 0.845/0.813,
    energy balance 50.8/16.9 TWh) — drift expected as new data arrives

Usage: python3 scripts/ev/05_checks.py
"""

import subprocess
import pandas as pd
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS = [
    "scripts/ev/00_pkw_fuel_savings.py",
    "scripts/ev/01_load_icct.py",
    "scripts/ev/02_hdv_fleet.py",
    "scripts/ev/03_hdv_displacement.py",
    "scripts/ev/04_combine.py",
    "scripts/ev/06_annual_estimate.py",
]


def run_script(script: str) -> bool:
    name = Path(script).name
    result = subprocess.run(
        [sys.executable, ROOT / script],
        capture_output=True, text=True
    )
    for line in result.stdout.strip().splitlines():
        print(f"  {line}")
    if result.returncode != 0:
        for line in result.stderr.strip().splitlines():
            print(f"  STDERR: {line}")
        print(f"  x {name} FEHLGESCHLAGEN")
        return False
    return True


ANNUAL_D_RANGE   = (0.5, 1.5)
ANNUAL_D_REF     = {"fuel_mb_d": 0.845, "crude_mb_d": 0.813}
ANNUAL_D_REF_TOL = 0.001

CHECK_Q      = "2026-Q2"
ENERGY_REF   = {"pe_saved_twh": 50.8, "pe_net_twh": 16.9}
ENERGY_REF_TOL = 0.05


def check_outputs() -> bool:
    ok = True
    files = {
        "data/transport/ev_icct_clean.csv":                   ["quarter", "heavy", "medium"],
        "data/transport/ev_hdv_fleet_quarterly.csv":           ["quarter", "fleet_heavy", "fleet_medium"],
        "data/transport/ev_hdv_fuel_savings.csv":              ["quarter", "diesel_heavy_b_d", "diesel_medium_b_d"],
        "data/transport/ev_transport_combined_quarterly.csv":  ["quarter", "pkw_benzin_b_d", "total_fuel_b_d"],
        "data/transport/ev_transport_annual_estimate.csv":     ["year", "fuel_mb", "crude_mb"],
    }
    for rel_path, required_cols in files.items():
        path = ROOT / rel_path
        if not path.exists():
            print(f"  x Datei fehlt: {rel_path}")
            ok = False
            continue
        df = pd.read_csv(path)
        if df.empty:
            print(f"  x Datei leer: {rel_path}")
            ok = False
            continue
        missing_cols = [c for c in required_cols if c not in df.columns]
        if missing_cols:
            print(f"  x Spalten fehlen in {rel_path}: {missing_cols}")
            ok = False
            continue
        for col in [c for c in df.columns if c not in ("quarter", "type", "period")]:
            if df[col].isnull().any():
                print(f"  x Fehlende Werte in {rel_path}: {col}")
                ok = False
            if pd.api.types.is_numeric_dtype(df[col]) and (df[col] < 0).any():
                print(f"  x Negative Werte in {rel_path}: {col}")
                ok = False
        if ok:
            print(f"  OK {rel_path}  ({len(df)} Zeilen)")
    return ok


def check_annual_sanity(ok_ref: list) -> None:
    """Hard: annual kachel must stay within sanity range."""
    path = ROOT / "data/transport/ev_transport_annual_estimate.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    if df.empty:
        return
    row = df.iloc[0]
    lo, hi = ANNUAL_D_RANGE
    for col in ("fuel_mb_d", "crude_mb_d"):
        val = float(row[col])
        if not (lo <= val <= hi):
            print(f"  x {col}={val:.3f} ausserhalb Sanity-Bereich [{lo}, {hi}] mb/d — HARDFAIL")
            ok_ref[0] = False
        else:
            print(f"  OK {col}={val:.3f} in [{lo}, {hi}] mb/d")


def check_annual_ref() -> None:
    """Soft: compare against development reference targets, warn only."""
    path = ROOT / "data/transport/ev_transport_annual_estimate.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    if df.empty:
        return
    row = df.iloc[0]
    for col, target in ANNUAL_D_REF.items():
        val = float(row[col])
        ok = abs(val - target) <= ANNUAL_D_REF_TOL
        status = "OK" if ok else f"WARN (Entwicklungsreferenz {target:.3f})"
        print(f"  {col}={val:.3f}  {status}")


def check_energy_ref() -> None:
    """Soft: compare Q2 2026 energy balance against reference targets, warn only."""
    path = ROOT / "data/transport/ev_hdv_fuel_savings.csv"
    if not path.exists():
        return
    df = pd.read_csv(path)
    row = df[df["quarter"] == CHECK_Q]
    if row.empty:
        print(f"  {CHECK_Q} nicht gefunden — kein Referenzabgleich")
        return
    for col, target in ENERGY_REF.items():
        val = float(row[col].iloc[0])
        ok = abs(val - target) / target <= ENERGY_REF_TOL
        status = "OK" if ok else f"WARN (Entwicklungsreferenz ~{target} TWh)"
        print(f"  {CHECK_Q} {col}={val:.3f} TWh  {status}")


def main() -> None:
    print("=" * 60)
    print("CEM EV Pipeline — Vollstaendige Pruefung")
    print("=" * 60)

    all_ok = True
    for script in SCRIPTS:
        name = Path(script).name
        print(f"\n[{name}]")
        if not run_script(script):
            all_ok = False

    print(f"\n[Output-Dateien]")
    if not check_outputs():
        all_ok = False

    print(f"\n[Sanity-Check Jahreskachel ({ANNUAL_D_RANGE[0]}–{ANNUAL_D_RANGE[1]} mb/d)]")
    ok_ref_sanity = [True]
    check_annual_sanity(ok_ref_sanity)
    if not ok_ref_sanity[0]:
        all_ok = False

    print(f"\n[Referenzwerte Jahreskachel (nur Warnung, kein Abbruch)]")
    check_annual_ref()

    print(f"\n[Referenzwerte Energiebilanz {CHECK_Q} (nur Warnung, kein Abbruch)]")
    check_energy_ref()

    print("\n" + "=" * 60)
    if all_ok:
        print("ERGEBNIS: Alle Pruefungen bestanden")
    else:
        print("ERGEBNIS: Mindestens eine Pruefung fehlgeschlagen")
    print("=" * 60)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
