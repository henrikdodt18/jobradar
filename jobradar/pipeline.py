"""Kompletter Suchlauf: Ort -> Firmen -> Websites crawlen + Jobbörse -> bewerten -> Bericht."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import firmen as firmen_mod
from . import geo, jobboersen, scoring, speicher


def lauf(ort="Ostercappeln", minuten=50, begriffe=None, extra_begriffe=None,
         mit_ba=True, mit_websites=True, mit_laeden=False, eigene_liste=None,
         nur_eigene=False, max_firmen=None, threads=24, log=print, fortschritt=None):
    t0 = time.time()
    begriffe = begriffe or []
    log(f"Ort: {ort} – max. {minuten} min Fahrzeit")
    start = geo.geocode(ort)
    log(f"  Koordinaten: {start[0]:.4f}, {start[1]:.4f}")

    jobs, statistik = [], {"firmen": 0, "mit_karriereseite": 0, "seiten": 0}

    if mit_ba:
        log("1) Jobbörse der Bundesagentur für Arbeit …")
        jobs += jobboersen.ba_alle(begriffe, ort, start, minuten, log)

    if mit_websites:
        log("2) Unternehmen im Umkreis ermitteln …")
        liste = firmen_mod.sammle(start, minuten, mit_laeden, eigene_liste, nur_eigene, log)
        # Startliste & eigene Liste zuerst, dann nach Fahrzeit
        liste.sort(key=lambda f: (f["quelle"] == "OSM", f.get("fahrzeit") or 0))
        if max_firmen:
            liste = liste[:max_firmen]
        statistik["firmen"] = len(liste)
        log(f"3) Durchsuche {len(liste)} Firmenwebsites ({threads} parallel) …")
        from .crawler import crawl_firma
        fertig = 0
        with ThreadPoolExecutor(max_workers=threads) as ex:
            futs = {ex.submit(crawl_firma, f): f for f in liste}
            for fu in as_completed(futs):
                fertig += 1
                f = futs[fu]
                try:
                    gef, seiten, karriere = fu.result()
                    jobs += gef
                    statistik["seiten"] += seiten
                    statistik["mit_karriereseite"] += int(karriere)
                except Exception as e:
                    log(f"  Fehler bei {f['domain']}: {e.__class__.__name__}")
                if fortschritt:
                    fortschritt(fertig, len(liste), f["domain"])
                if fertig % 100 == 0:
                    log(f"  … {fertig}/{len(liste)} Websites, bisher {len(jobs)} Stellen")

    log("4) Bewerte Stellen …")
    for j in jobs:
        s, k, g = scoring.bewerte(j.get("titel", ""), j.get("text", ""), extra_begriffe)
        j["score"], j["kategorie"], j["gruende"] = s, k, g
    jobs = _dedupe(jobs)
    speicher.markiere_neu(jobs)
    jobs.sort(key=lambda j: (-j["score"], j.get("fahrzeit") or 999))
    statistik["dauer_min"] = round((time.time() - t0) / 60, 1)
    statistik["stellen"] = len(jobs)
    statistik["top"] = sum(j["kategorie"] == "Top-Match" for j in jobs)
    statistik["interessant"] = sum(j["kategorie"] == "Interessant" for j in jobs)
    log(f"Fertig in {statistik['dauer_min']} min: {len(jobs)} Stellen, "
        f"{statistik['top']} Top-Matches, {statistik['interessant']} interessant.")
    links = jobboersen.such_links(begriffe[:12], ort, geo.max_luftlinie_km(minuten) / 1.2)
    return jobs, statistik, links


def _dedupe(jobs):
    """Gleiche Stelle aus Arbeitsagentur und Firmenwebsite -> Firmenwebsite bevorzugen."""
    import re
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
