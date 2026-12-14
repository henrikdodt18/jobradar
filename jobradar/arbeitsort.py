"""Echten Arbeitsort aus der Anzeige lesen und Fahrzeit dorthin prüfen.

Bei Firmenwebsites kennt der Crawler nur den Firmensitz. Große Gruppen listen aber Stellen an
vielen Standorten (z.B. Dortmund, Duisburg, Hamburg). Hier wird der Ort aus dem strukturierten
Feld der Anzeige, aus "Standort:/Arbeitsort:"-Angaben im Text oder aus Ortslisten im Titel gelesen,
geocodiert und die Fahrzeit berechnet. Liegt KEIN genannter Ort im Umkreis, fliegt die Stelle raus.
"""
import re
from concurrent.futures import ThreadPoolExecutor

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


def _geocode(name, bias):
    k = name.lower()
    if k in _cache:
        return _cache[k]
    pos = None
    try:
        r = net.get(geo.PHOTON, headers=geo.OSM_HEADER, timeout=15, max_sekunden=15,
                    params={"q": name, "limit": 1, "lat": bias[0], "lon": bias[1], "lang": "de",
                            "osm_tag": "place"})
        f = (r.json().get("features") or [None])[0]
        if f:
            if (f.get("properties") or {}).get("countrycode", "DE").upper() not in ("DE",):
                pos = "AUSLAND"
            else:
                lon, lat = f["geometry"]["coordinates"]
                pos = (float(lat), float(lon))
    except Exception:
        pos = None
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
    log(f"  Arbeitsorte: {len(namen)} verschiedene Orte aus {len(plan)} Anzeigen werden geprüft …")
    with ThreadPoolExecutor(max_workers=4) as ex:
        coords = dict(zip(namen, ex.map(lambda n: _geocode(n, start), namen)))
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
