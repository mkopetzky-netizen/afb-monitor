# AFB-Monitor

Überwacht die [AGES-Zonenkarte](https://ahds.ages.at/tkh_zonenkarte) auf neue oder aufgehobene **AFB-Sperrzonen** (Amerikanische Faulbrut) in Österreich.

## Was es macht

Das Skript prüft die öffentliche AGES-API auf aktive Sperrzonen. Wenn sich etwas geändert hat (neue Zone oder aufgehobene Zone), gibt es einen formatierten Meldungstext aus. Wenn nichts neu ist, gibt es nichts aus.

Beispielausgabe bei einer Änderung:
```
🐝 AFB-Sperrkreis – Änderung in Österreich

➕ Neu (1):
  • AFB-2026-042 – Sperrzone – seit 2026-05-15 – 3.14 km² – 📍 Grieskirchen, OÖ

🔗 https://ahds.ages.at/tkh_zonenkarte
```

## Voraussetzungen

- Python 3.8+
- Keine zusätzlichen Pakete (nur Standardbibliothek)

## Verwendung

```bash
python3 monitor.py
```

Beim **ersten Lauf** speichert das Skript den aktuellen Stand als Baseline und gibt nichts aus.
Ab dem **zweiten Lauf** werden Änderungen gemeldet.

Der Zustand wird in `state.json` im selben Verzeichnis gespeichert.

## Automatisierung

Das Skript eignet sich für einen Cron-Job, z.B. alle 6 Stunden:

```
0 */6 * * * cd /pfad/zu/afb-monitor && python3 monitor.py
```

Die Ausgabe kann dann per Mail, Telegram, Signal o.ä. weitergeleitet werden.

## Datenquellen

- Zonendaten: `https://geogis.ages.at/TKH_Zonenkarte/zonen.json` (AGES, öffentlich)
- Ortsbestimmung: [Nominatim / OpenStreetMap](https://nominatim.openstreetmap.org) (öffentlich, rate-limited)

## Lizenz

MIT
