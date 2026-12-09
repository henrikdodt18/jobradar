# JobRadar – Anleitung

## Einmalig einrichten
1. Python installieren: https://www.python.org/downloads/ (Windows: Haken bei **"Add python.exe to PATH"** setzen).
2. Diesen Ordner entpacken, z. B. nach `Dokumente\JobRadar`.

## Starten
- **Windows:** Doppelklick auf `JobRadar_starten_Windows.bat`
- **Mac:** Rechtsklick auf `JobRadar_starten_Mac.command` → Öffnen

Beim ersten Start werden die Pakete installiert (1–2 Minuten). Danach öffnet sich der Browser mit dem Suchfeld.
Dort Ort und Fahrzeit einstellen und auf **Suche starten** klicken.

Tipp für den ersten Test: „Max. Websites“ auf 100 setzen. Ein voller Lauf dauert 20–60 Minuten.

## Was wird durchsucht?
| Quelle | Wie |
|---|---|
| Jobbörse der Arbeitsagentur | offizielle Schnittstelle, ca. 30 Suchbegriffe, enthält auch viele StepStone-/Indeed-Anzeigen |
| **Alle Firmenwebsites im Umkreis** | Firmen aus OpenStreetMap (alle Betriebe mit eingetragener Website) + Startliste mit 57 großen Arbeitgebern der Region + deine eigene Liste |
| Auf jeder Website | Karriereseite suchen → Stellen auslesen (Google-Jobs-Markup, Personio, Softgarden, Recruitee, Greenhouse, Lever, SmartRecruiters, Listen mit „(m/w/d)“ …) |
| StepStone, Indeed, LinkedIn, XING | verbieten automatisches Auslesen → fertige Such-Links im Bericht (1 Klick) |

Die Fahrzeit wird über OpenStreetMap-Routing (OSRM) berechnet. Ist das nicht erreichbar, wird sie geschätzt.

## Ergebnis
- Tabelle im Browser, filterbar, mit Score (≥ 60 Top-Match, ≥ 30 interessant)
- Excel-Datei und HTML-Bericht im Ordner `ergebnisse/`
- Stellen, die seit dem letzten Lauf neu sind, sind mit **NEU** markiert. Am besten einmal pro Woche laufen lassen.

## Anpassen
- **Fehlt eine Firma?** In `firmen_eigene.txt` (oder in der App) eintragen: `Firmenname; https://www.firma.de`
- **Bewertung ändern:** `jobradar/profil.py` – Begriffe und Punkte frei änderbar.
- **Kommandozeile:** `python -m jobradar --ort Ostercappeln --minuten 50`

## Grenzen (ehrlich)
- Es gibt kein vollständiges amtliches Firmenverzeichnis mit Websites. OpenStreetMap deckt die meisten Firmen ab, aber nicht alle → eigene Liste ergänzen.
- Manche Karriereseiten laden Stellen nur per JavaScript oder blocken Bots. Die Anzahl siehst du im Bericht („mit Karriereseite“).
- robots.txt der Websites wird respektiert.

## Online-Variante (ohne Installation)
Das Repository enthält einen GitHub-Workflow (`.github/workflows/jobradar.yml`):
- Er sucht **jeden Montag** automatisch und stellt die Ergebnisse auf die GitHub-Pages-Seite des Repositorys.
- **Neue Suche mit anderem Ort/Radius:** Auf GitHub unter *Actions → JobRadar-Suche → Run workflow* Ort und Minuten eintragen und starten. Nach 20–60 Minuten ist die Seite aktualisiert.

## Stellenbeschreibungen lesen (KI)
Für die aussichtsreichsten Stellen (bis zu 1.200 je Lauf) lädt JobRadar den Anzeigentext. Ist auf GitHub das Secret
`ANTHROPIC_API_KEY` hinterlegt (Settings → Secrets and variables → Actions → New repository secret), bewertet
Claude jede dieser Stellen gegen das Profil in `jobradar/profil.py` (KI_PROFIL) mit 0–100 Punkten und einem Satz
Begründung. Ohne Schlüssel läuft alles weiter, dann bewerten Regeln Titel und Beschreibung.
Modell wechseln: Repository-Variable `JOBRADAR_MODELL` setzen (Standard `claude-opus-5-5`).
