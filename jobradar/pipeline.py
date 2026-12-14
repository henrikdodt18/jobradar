"""Suchlauf: Ort -> Firmen -> Websites crawlen + Jobbörse -> bewerten -> Bericht.

Für den Server ist der Lauf in drei Schritte geteilt, damit viele Rechner parallel crawlen:
  vorbereiten()  -> Firmenliste + Arbeitsagentur-Treffer als JSON
  crawle_teil()  -> ein Teil der Firmenliste (z.B. Teil 3 von 10)
  abschliessen() -> alles zusammenführen, bewerten, Bericht
lauf() macht alles in einem Rutsch (lokal / Streamlit).
"""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import firmen as firmen_mod
from . import geo, jobboersen, scoring, speicher


def vorbereiten(ort, minuten, begriffe, mit_ba=True, mit_websites=True, mit_laeden=False,
                eigene_liste=None, nur_eigene=False, max_firmen=None, log=print):
    log(f"Ort: {ort} – max. {minuten} min Fahrzeit")
    start = geo.geocode(ort)
    log(f"  Koordinaten: {start[0]:.4f}, {start[1]:.4f}")
    ba = []
    if mit_ba:
        log("1) Jobbörse der Bundesagentur für Arbeit …")
        ba = jobboersen.ba_alle(begriffe, ort, start, minuten, log)
        log(f"  {len(ba)} Stellen der Arbeitsagentur innerhalb {minuten} min")
    liste = []
    if mit_websites:
        log("2) Unternehmen im Umkreis ermitteln …")
        liste = firmen_mod.sammle(start, minuten, mit_laeden, eigene_liste, nur_eigene, log)
        liste.sort(key=lambda f: (f["quelle"] == "OSM", f.get("fahrzeit") or 0))
        if ba:
            bekannt = {f["domain"] for f in liste}
            extra = [f for f in jobboersen.arbeitgeber_firmen(ba) if f["domain"] not in bekannt
                     and not any(f["domain"].endswith("." + d) for d in bekannt)]
            log(f"  + {len(extra)} weitere Arbeitgeber-Websites aus der Arbeitsagentur")
            liste += extra
        if max_firmen:
            liste = liste[:max_firmen]
    return start, ba, liste


def crawle_liste(liste, threads=24, log=print, fortschritt=None, max_minuten=None):
    """Crawlt alle Firmen parallel. max_minuten: danach abbrechen und Bisheriges zurückgeben."""
    from concurrent.futures import TimeoutError as FutTimeout
    from .crawler import crawl_firma
    jobs, stat = [], {"firmen": len(liste), "mit_karriereseite": 0, "seiten": 0, "abgebrochen": 0}
    log(f"3) Durchsuche {len(liste)} Firmenwebsites ({threads} parallel) …")
    fertig = 0
    ex = ThreadPoolExecutor(max_workers=threads)
    futs = {ex.submit(crawl_firma, f): f for f in liste}
    try:
        for fu in as_completed(futs, timeout=max_minuten * 60 if max_minuten else None):
            fertig += 1
            f = futs[fu]
            try:
                gef, seiten, karriere = fu.result()
                jobs += gef
                stat["seiten"] += seiten
                stat["mit_karriereseite"] += int(karriere)
            except Exception as e:
                log(f"  Fehler bei {f['domain']}: {e.__class__.__name__}")
            if fortschritt:
                fortschritt(fertig, len(liste), f["domain"])
            if fertig % 100 == 0:
                log(f"  … {fertig}/{len(liste)} Websites, bisher {len(jobs)} Stellen")
    except FutTimeout:
        offen = [futs[f]["domain"] for f in futs if not f.done()]
        stat["abgebrochen"] = len(offen)
        log(f"  Zeitlimit erreicht – {len(offen)} Websites übersprungen: {', '.join(offen[:20])}")
    ex.shutdown(wait=False, cancel_futures=True)
    return jobs, stat


def browser_durchgang(liste, jobs, stat, max_minuten=25, parallel=6, log=print):
    """Karriereseiten im echten Browser öffnen und zusätzliche Stellen ergänzen."""
    from . import browser
    from .crawler import fertigstellen
    kandidaten = [f for f in liste if f.get("_k_urls")]
    # Seiten mit wenigen Funden zuerst – dort steckt am ehesten eine nachgeladene Liste
    kandidaten.sort(key=lambda f: (f.get("_n_jobs", 0) > 3, f.get("fahrzeit") or 99))
    vorhanden = {(j.get("domain"), re.sub(r"\W+", "", (j.get("titel") or "").lower())) for j in jobs}
    neu = 0
    for firma, gef, seiten in browser.rendere(kandidaten, parallel, max_minuten, log):
        stat["browser_seiten"] = stat.get("browser_seiten", 0) + seiten
        for j in fertigstellen(firma, gef):
            k = (j["domain"], re.sub(r"\W+", "", j["titel"].lower()))
            if k in vorhanden:
                continue
            vorhanden.add(k)
            jobs.append(j)
            neu += 1
    stat["browser_neu"] = stat.get("browser_neu", 0) + neu
    log(f"  Browser: {neu} zusätzliche Stellen gefunden")
    return jobs


def abschliessen(jobs, stat, begriffe, ort, minuten, extra_begriffe=None, log=print,
                 lese_beschreibungen=True, start=None):
    from . import ki
    log("4) Bewerte Stellen …")

    def regeln():
        for j in jobs:
            s, k, g = scoring.bewerte(j.get("titel", ""), j.get("text", ""), extra_begriffe)
            j["score"], j["kategorie"], j["gruende"] = s, k, g

    regeln()
    jobs = _dedupe(jobs)
    if lese_beschreibungen:
        n = ki.beschreibungen_laden(jobs, log)
        log(f"  {n} Beschreibungen gelesen")
        regeln()
        n_ki = ki.ki_bewerten(jobs, log)
        stat["ki_bewertet"] = n_ki
        for j in jobs:
            if j.get("ki_passung") is not None:
                p = j["ki_passung"]
                j["regel_score"] = j["score"]
                j["score"] = p
                j["kategorie"] = ("Top-Match" if p >= 70 else "Interessant" if p >= 45
                                  else "Vielleicht" if p >= 25 else "Unpassend")
    from . import arbeitsort, pruefung
    try:
        arbeitsort.pruefe_alle(jobs, tuple(start) if start else geo.geocode(ort), minuten, log)
    except Exception as e:
        log(f"  Arbeitsort-Prüfung übersprungen: {e.__class__.__name__}")
    pruefung.anwenden(jobs, log)
    for j in jobs:
        j["ort"] = j.get("ort") or j.get("firmen_ort") or ""
    speicher.markiere_neu(jobs)
    jobs.sort(key=lambda j: (-j["score"], j.get("fahrzeit") or 999))
    stat["stellen"] = len(jobs)
    stat["top"] = sum(j["kategorie"] == "Top-Match" for j in jobs)
    stat["interessant"] = sum(j["kategorie"] == "Interessant" for j in jobs)
    stat["ungeprueft"] = sum(j["kategorie"] == "Nicht prüfbar" for j in jobs)
    stat["aussortiert"] = sum(j["kategorie"] == "Aussortiert" for j in jobs)
    links = jobboersen.such_links(begriffe[:12], ort, geo.max_luftlinie_km(minuten) / 1.2)
    log(f"Fertig: {len(jobs)} Stellen, {stat['top']} Top-Matches, {stat['interessant']} interessant.")
    return jobs, stat, links


def lauf(ort="Ostercappeln", minuten=40, begriffe=None, extra_begriffe=None,
         mit_ba=True, mit_websites=True, mit_laeden=False, eigene_liste=None,
         nur_eigene=False, max_firmen=None, threads=24, log=print, fortschritt=None):
    t0 = time.time()
    begriffe = begriffe or []
    _, ba, liste = vorbereiten(ort, minuten, begriffe, mit_ba, mit_websites, mit_laeden,
                               eigene_liste, nur_eigene, max_firmen, log)
    jobs, stat = crawle_liste(liste, threads, log, fortschritt) if liste else \
        ([], {"firmen": 0, "mit_karriereseite": 0, "seiten": 0})
    jobs, stat, links = abschliessen(ba + jobs, stat, begriffe, ort, minuten, extra_begriffe, log)
    stat["dauer_min"] = round((time.time() - t0) / 60, 1)
    return jobs, stat, links


# ---------- Hilfen für die verteilte Ausführung auf dem Server ----------

def speichere_json(obj, pfad):
    os.makedirs(os.path.dirname(pfad) or ".", exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def lade_json(pfad):
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)


def _dedupe(jobs):
    """Gleiche Stelle aus Arbeitsagentur und Firmenwebsite -> Firmenwebsite bevorzugen."""
    beste = {}
    for j in jobs:
        firma = re.sub(r"(gmbh|co\.?|kg|se|ag|&|\+|\W)+", "", (j.get("unternehmen") or "").lower())[:12]
        titel = re.sub(r"\(.*?\)|\W+", "", (j.get("titel") or "").lower())
        k = firma + "|" + titel
        if k not in beste or (beste[k]["quelle"] != "Firmenwebsite" and j["quelle"] == "Firmenwebsite"):
            if k in beste and beste[k].get("fahrzeit") and not j.get("fahrzeit"):
                j["fahrzeit"] = beste[k]["fahrzeit"]
            beste[k] = j
    return list(beste.values())
