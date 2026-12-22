"""Echten Arbeitsort aus der Anzeige lesen und Fahrzeit dorthin prüfen.

Bei Firmenwebsites kennt der Crawler nur den Firmensitz. Große Gruppen listen aber Stellen an
vielen Standorten (z.B. Dortmund, Duisburg, Hamburg). Hier wird der Ort aus dem strukturierten
Feld der Anzeige, aus "Standort:/Arbeitsort:"-Angaben im Text oder aus Ortslisten im Titel gelesen,
geocodiert und die Fahrzeit berechnet. Liegt KEIN genannter Ort im Umkreis, fliegt die Stelle raus.
"""
import json
import os
import re
import time

from . import geo, net

FELD_RX = re.compile(
    r"(?:standorte?|arbeitsorte?|einsatzorte?|dienstorte?|dienstsitz|location|locations|arbeitsplatz)"
    r"\s*[:：]\s*([^\n|•;:]{3,90})", re.I)
TITEL_IN_RX = re.compile(r"\bin ([A-ZÄÖÜ][a-zäöüß]+(?:[ -][A-ZÄÖÜ][a-zäöüß]+)?)\s*(?:\(|m/w|w/m|$|,| -)")
TITEL_LISTE_RX = re.compile(r",\s*([A-ZÄÖÜ][^,()]{2,40}(?:,[A-ZÄÖÜ][^,()]{2,40})+)\s*$")
UEBERALL_RX = re.compile(r"remote|home\s*-?office|mobil(es)?\s+arbeit|deutschlandweit|bundesweit|"
                         r"\bhybrid\b|ortsunabhängig|germany-wide", re.I)
KEIN_ORT = re.compile(r"^(vollzeit|teilzeit|deutschland|germany|dach|europa|europe|hauptsitz|zentrale|"
                      r"headquarter|hq|unbefristet|befristet|sofort|ab sofort|nach vereinbarung|vor ort|"
                      r"werk|büro|office|niederlassung|verschiedene|diverse|mehrere|alle|nrw|niedersachsen|"
                      r"nordrhein-westfalen|norddeutschland|region)\b", re.I)

_cache = {}


def _orte(j):
    roh = []
    if j.get("ort"):
        roh.append(j["ort"])
    w = re.search(r"myworkdayjobs\.com/[^/]+/[^/]+/job/([^/]+)/", j.get("url") or "")
    if w:  # Workday-Links enthalten den Standort, z.B. .../job/Madrid/...
        roh.append(re.sub(r"[-_]+", " ", w.group(1)))
    m = TITEL_LISTE_RX.search(j.get("titel") or "")
    if m:
        roh.append(m.group(1))
    m = TITEL_IN_RX.search(j.get("titel") or "")
    if m:
        roh.append(m.group(1))
    for m in FELD_RX.finditer((j.get("text") or "")[:6000]):
        roh.append(m.group(1))
    orte = []
    for r in roh:
        if UEBERALL_RX.search(r):
            return None  # ortsunabhängig -> nicht aussortieren
        for t in re.split(r",|/|\||\bund\b|\boder\b|\s-\s|·", r):
            t = re.sub(r"\(.*?\)|\d{5}|\bbei\b.*$", "", t).strip(" .-–")
            t = re.sub(r"\ba\.\s*", "am ", re.sub(r"\bi\.\s*", "im ", t))
            if 3 <= len(t) <= 35 and t[:1].isupper() and not KEIN_ORT.match(t) and len(t.split()) <= 4:
                orte.append(t)
    return list(dict.fromkeys(orte))[:6]


CACHE_DATEI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "orte_cache.json")


def _lade_cache():
    try:
        with open(CACHE_DATEI, encoding="utf-8") as f:
            for k, v in json.load(f).items():
                _cache[k] = tuple(v) if isinstance(v, list) else v
    except Exception:
        pass


def _speichere_cache():
    try:
        with open(CACHE_DATEI, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in _cache.items() if v}, f, ensure_ascii=False, indent=0, sort_keys=True)
    except Exception:
        pass


def _photon(name, bias):
    for versuch in range(4):
        try:
            r = net.get(geo.PHOTON, headers=geo.OSM_HEADER, timeout=15, max_sekunden=15,
                        params={"q": name, "limit": 1, "lat": bias[0], "lon": bias[1], "lang": "de",
                                "osm_tag": "place"})
            if r.status_code in (429, 502, 503, 504):
                time.sleep(4 * (versuch + 1))
                continue
            f = (r.json().get("features") or [None])[0]
            if not f:
                return None
            if (f.get("properties") or {}).get("countrycode", "DE").upper() != "DE":
                return "AUSLAND"
            lon, lat = f["geometry"]["coordinates"]
            return (float(lat), float(lon))
        except Exception:
            time.sleep(3 * (versuch + 1))
    return "FEHLER"


def _nominatim(name):
    try:
        r = net.get(geo.NOMINATIM, headers=geo.OSM_HEADER, timeout=15, max_sekunden=15,
                    params={"q": name, "format": "json", "limit": 1, "featuretype": "settlement"})
        d = r.json()
        if d:
            return (float(d[0]["lat"]), float(d[0]["lon"]))
    except Exception:
        pass
    return None


def _geocode(name, bias):
    """Langsam und höflich (Ortsdienste drosseln sonst), mit dauerhaftem Zwischenspeicher."""
    k = name.lower()
    if k in _cache:
        return _cache[k]
    pos = _photon(name, bias)
    if pos == "FEHLER":
        pos = _nominatim(name)
    time.sleep(1.1)
    _cache[k] = pos
    return pos


def pruefe_alle(jobs, start, minuten, log=print):
    """Setzt j['ort']/j['fahrzeit'] auf den echten Arbeitsort; markiert Stellen außerhalb mit
    j['ort_raus'] = Begründung."""
    kandidaten = [j for j in jobs if j.get("quelle") == "Firmenwebsite" and j.get("score", 0) >= 20]
    plan = {}
    for j in kandidaten:
        o = _orte(j)
        if o:
            plan[id(j)] = o
    namen = sorted({o for v in plan.values() for o in v})
    if not namen:
        return 0
    _lade_cache()
    # Orte mit bekannten Koordinaten (aus den Arbeitsagentur-Anzeigen) direkt übernehmen
    for j in jobs:
        if j.get("lat") and j.get("lon") and j.get("ort"):
            _cache.setdefault(j["ort"].split(",")[0].strip().lower(), (j["lat"], j["lon"]))
    log(f"  Arbeitsorte: {len(namen)} verschiedene Orte aus {len(plan)} Anzeigen werden geprüft …")
    coords = {}
    for n in namen[:250]:
        coords[n] = _geocode(n, start)
    _speichere_cache()
    ausland = {n for n in namen if coords.get(n) == "AUSLAND"}
    bekannt = [n for n in namen if coords.get(n) and n not in ausland]
    zeiten = dict(zip(bekannt, geo.fahrzeiten(start, [coords[n] for n in bekannt], log))) if bekannt else {}
    raus = 0
    for j in kandidaten:
        alle = plan.get(id(j), [])
        o = [n for n in alle if n in zeiten]
        if not o:
            if alle and all(n in ausland for n in alle):
                j["ort_raus"] = f"✗ Arbeitsort {alle[0]} im Ausland"
                raus += 1
            continue
        bester = min(o, key=lambda n: zeiten[n])
        if zeiten[bester] <= minuten + 3:
            j["ort"], j["fahrzeit"] = bester, zeiten[bester]
        else:
            j["ort_raus"] = f"✗ Arbeitsort {bester} ({zeiten[bester]:.0f} min) außerhalb des Umkreises"
            raus += 1
    log(f"  Arbeitsorte: {raus} Stellen liegen außerhalb von {minuten} min")
    return raus
