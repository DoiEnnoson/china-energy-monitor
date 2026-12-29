# ICCT-Lkw-Daten: Update-Verfahren

**Datenquelle:** ICCT Global EV Market Monitor, Zero-emission vehicle sales by segment, China
**Erscheinungsrhythmus:** quartalsweise, ca. 6–8 Wochen nach Quartalsende
**Wo prüfen:** https://theicct.org/data-tools/global-ev-market-monitor/

---

## Schritt-für-Schritt

**1. Neue Datei herunterladen**

ICCT-Seite aufrufen → "Regional EV Sales" → China → Download CSV.
Datei umbenennen nach Schema:

```
ICCT-regional-sales_China_2020-YYYY_abrufdatumYYMMDD.csv
```

Beispiel für Q3 2026, abgerufen am 15.02.2027:
```
ICCT-regional-sales_China_2020-2026-Q3_abruf270215.csv
```

**2. Datei ablegen**

```
data/transport/icct_raw/ICCT-regional-sales_China_2020-YYYY_abrufdatumYYMMDD.csv
```

Die alte Datei kann im Verzeichnis bleiben (kein Konflikt), solange sie nicht
in `ev_parameters.yaml` referenziert wird.

**3. ev_parameters.yaml aktualisieren**

```yaml
input_files:
  icct_sales: "ICCT-regional-sales_China_2020-YYYY_abrufdatumYYMMDD.csv"
```

**4. Prüflauf**

```bash
cd /Users/hado/Documents/GitHub/china-energy-monitor
python scripts/ev/05_checks.py
```

Erwartet: `ERGEBNIS: Alle Pruefungen bestanden`. Die Referenzwert-WARNungen
(0.845/0.813, Q2 2026 Energiebilanz) sind normal und kein Fehler.

**5. Committen und pushen**

```bash
git add data/transport/icct_raw/ config/ev_parameters.yaml data/transport/ev_*.csv
git commit -m "data: update ICCT HDV sales through YYYY-QN"
git push
```

---

## Was 01_load_icct.py prüft

Das Skript prüft automatisch, ob Q2 2026 identische Werte hat wie beim ersten
Einpflegen (heavy=96157, medium=61817). Falls ICCT diese Periode rückwirkend
korrigiert, bricht das Skript mit FEHLER ab. Das ist gewollt: Die Datei wird ohnehin von Hand eingespielt, der Fehler fällt beim eigenen Prüflauf auf. In diesem Fall:

- Neue Werte aus der CSV ablesen
- `CHECK_HEAVY` und `CHECK_MEDIUM` in `scripts/ev/01_load_icct.py` aktualisieren
- Kurzen Kommentar mit Datum und Revisionsgrund ergänzen

---

## Einmalig pro Jahr: Kacheljahr anpassen

In `config/ev_parameters.yaml`:

```yaml
annual_estimate:
  year: 2027   # auf neues Kacheljahr setzen
```

Nach dem Jahreswechsel (sobald mindestens Q1 des neuen Jahres in den CPCA-Daten
vorhanden ist) das Kacheljahr auf das laufende Jahr setzen.
