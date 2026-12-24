# HDV-Test: Status und Übernahme-Fahrplan ins CEM

Stand: 24.12.2026 · Verfasst nach Abschluss der Testphase

---

## Was gebaut wurde

Das Repository `DoiEnnoson/HDV-Test` erweitert das bestehende PKW-Ölverdrängungsmodell um den HDV-Sektor (Schwerlkw ab 12 t, Mittellkw 3,5–12 t, Busse in V1 ausgeschlossen). Die Testumgebung ist vollständig und sauber abgeschlossen.

**Live:** https://doiennoson.github.io/HDV-Test/

---

## Aktueller Stand (geprüft 24.12.2026)

### Datenmodell

Dreiskript-Architektur: `01_load_icct → 02_hdv_fleet → 03_hdv_displacement → 04_combine → 05_checks`. Alle Parameter ausnahmslos in `config/parameters.yaml`, kein hartcodierter Wert im Skriptcode. Pipeline läuft auf frischem Klon ohne Fehler durch.

**Prüfwerte Q2 2026 (alle bestanden):**

| Größe | Wert |
|---|---|
| Gesamtverdrängung | ~563.000 b/d (Kraftstoffbarrel, Benzin + Diesel) |
| Schwerlkw (δ = 0,78) | ~166.000 b/d |
| Mittellkw (δ = 1,0) | ~39.000 b/d |
| PKW (Benzin, aus CEM) | ~358.000 b/d |
| PE eingespart (brutto, kombiniert) | 93,9 TWh/Quartal |
| PE netto (kombiniert) | 34,0 TWh/Quartal |

### Dashboard (GitHub Pages)

Drei Grafiken, Chart.js 4.4.4, CEM-Farbschema:

1. **Gesamtgrafik** — gestapelte Fläche, PKW + Lkw, Kraftstoffbarrel/Tag
2. **HDV-Einzelgrafik** — gestapelte Fläche, nur Lkw, Diesel-b/d
3. **Energiebilanz** — bar+line mixed, PKW+HDV kombiniert, TWh/Quartal (PE eingespart teal, Stromaufwand orange negativ, Netto gelbe Linie) — identische Struktur wie CEM `pe-balance`

Alle Daten werden zur Laufzeit per `fetch` aus `data/output/transport_combined_quarterly.csv` via `raw.githubusercontent.com` geladen. KPI-Werte, Labels und Tagline aktualisieren sich automatisch beim nächsten Pipeline-Lauf.

### Dokumentation im HDV-Test-Repro

| Datei | Inhalt |
|---|---|
| `docs/konzept_v7.md` | Vollständiger Recherchebericht mit Entscheidungsprotokollen A–H |
| `docs/entscheidungen.md` | Quelldokument für Entscheidungen A–H mit Begründungen |
| `docs/methodik.md` | Technische Referenz: Architektur, Formeln, Parameter, Prüfwerte — kein Methodentext für die Website |
| `config/parameters.yaml` | Alle Modellparameter mit Quelle und Entscheidungsbuchstabe |

---

## Zwei kosmetische Reste (nicht dringend)

1. **Quellenzeile Gesamtgrafik:** Steht noch „PKW model unchanged" — korrekt wäre „passenger car model unchanged".
2. **`docs/umsetzungsplan.md`:** Erwähnt noch `web/test.html` (gelöscht). Als Plandokument historisch vertretbar.

---

## Übernahme ins CEM — Reihenfolge

### Schritt 1: Hardcodierte Parameter aus den Untertiteln entfernen

Die Untertitel und KPI-Subtexte nennen Parameter fest (δ = 0,78, 36,6 L/100 km, Netzfaktor 1,74 für 2026). Spätestens mit Daten für 2027 stimmt „grid factor 1.74 (2026)" nicht mehr.

Lösung: Parameterwerte aus einer zusätzlichen Konfigurations-CSV laden oder als Felder in `transport_combined_quarterly.csv` mitführen.

### Schritt 2: GitHub Actions Workflow

Damit die Pipeline in GitHub läuft und nicht nur lokal:

```
01_load_icct → 02_hdv_fleet → 03_hdv_displacement → 04_combine → 05_checks
```

Bei bestandener Prüfung CSV-Outputs committen. Voraussetzung dafür, dass das Dashboard sich bei neuen ICCT-Daten automatisch aktualisiert.

### Schritt 3: Methodentext schreiben und redigieren

`docs/methodik.md` ist eine technische Referenz. Für die Website wird ein redigierter Methodentext benötigt (F1/F2/F3, Busanmerkung, bekannte Überzeichnung durch F1 ~9 Prozent, Modellgrenzen). Schritt 7 aus dem HDV-Test-Umsetzungsplan, bisher nicht ausgeführt.

### Schritt 4: Übernahme ins CEM-Repository

- Skripte 01–04 ins CEM-Repo; `fuel_savings.csv` dort direkt lesen statt als Kopie
- Grafiken in die Website einbauen
- Entscheidung B treffen: Kachel auf der Startseite (vertagt aus V1)

---

## Modellparameter auf einen Blick

### Schwerlkw (GVW > 12 t)

| Parameter | Wert | Quelle |
|---|---|---|
| Diesel l/100 km | 36,6 (Sensitivität: 40,6) | ICCT ID-637 Tab. A1, Flottenmix gewichtet |
| km/Jahr | 65.000 | CATARC via ICCT ID-455 |
| δ | 0,78 | Gas-Lkw-Anteil ~22% im Bestand 2024 |
| kWh/100 km | 145,0 | ICCT ID-637 Tab. B2, gewichtet |
| Weibull k / λ | 2,5 / 9,8 Jahre | Peng et al. 2024 |

### Mittellkw (GVW 3,5–12 t)

| Parameter | Wert | Quelle |
|---|---|---|
| Diesel l/100 km | 11,0 | ICCT ID-637 Tab. A1, Solo-Lkw 3,5–4,5 t |
| km/Jahr | 42.000 | ICCT ID-637 Tab. C1 |
| δ | 1,0 | kein nennenswerter Gas-Anteil |
| kWh/100 km | 28,7 | ICCT ID-637 Tab. B2 |
| Weibull k / λ | 2,5 / 11,0 Jahre | Peng et al. 2024 |

### Gemeinsame Konstanten

| Parameter | Wert |
|---|---|
| Liter je Barrel | 158,99 |
| LHV Diesel | 9,80 kWh/l |
| WTT Diesel | 1,26 (JEC WTW v5) |
| Benzin-Yield | 0,43 (nur PKW-Rückrechnung) |
| Netzfaktor | linear interpoliert: 2,10 (2020) → 1,80 (2025) → 1,50 (2030) → 1,03 (2060) |
