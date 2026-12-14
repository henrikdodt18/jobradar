"""Firmenliste aufbauen: alle Unternehmen mit Website aus OpenStreetMap im Umkreis
+ Startliste bekannter Arbeitgeber der Region + deine eigene Liste (firmen_eigene.txt)."""
import csv
import os
import re
from urllib.parse import urlparse

from . import geo, net

OVERPASS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",  # war zuletzt am zuverlässigsten
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
# Letzte erfolgreiche Firmenliste – springt ein, wenn alle Kartenserver gleichzeitig ausfallen
OSM_CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "osm_cache.json")

HIER = os.path.dirname(os.path.abspath(__file__))
STARTLISTE = os.path.join(HIER, "startliste_region.csv")

# OSM-Kategorien, die praktisch nie Business-Development-/Referentenstellen haben
AUSSCHLUSS_AMENITY = {
    "restaurant", "cafe", "fast_food", "bar", "pub", "biergarten", "ice_cream", "place_of_worship",
    "kindergarten", "childcare", "school", "parking", "fuel", "toilets", "pharmacy", "doctors",
    "dentist", "veterinary", "clinic", "social_facility", "nightclub", "cinema", "theatre",
    "library", "community_centre", "post_office", "car_wash", "vending_machine", "atm",
    "driving_school", "fire_station", "police", "grave_yard", "hunting_stand", "shelter",
    "recycling", "charging_station", "bicycle_rental", "taxi", "marketplace", "arts_centre",
    "events_venue", "music_school", "prison", "funeral_hall", "townhall_x",
}
BEHALTE_AMENITY = {"bank", "university", "college", "hospital", "townhall", "research_institute"}

# Ketten/Großportale, die in OSM tausendfach vorkommen: einmal reicht (Dedupe per Domain)
# und reine Filial-Domains ohne Regionalbezug werden übersprungen.
KETTEN = re.compile(
    r"(aldi|lidl|rewe|edeka|netto|penny|kaufland|dm\.de|rossmann|mcdonalds|burgerking|subway|"
    r"deutschepost|dhl\.de|hermesworld|tchibo|kik-textil|takko|deichmann|fressnapf|"
    r"apotheke|shell\.|aral\.|esso\.|totalenergies|jet-tankstellen|westfalen\.com|"
    r"sparda|postbank|commerzbank|deutsche-bank|targobank|"
    r"booking\.com|facebook\.com|instagram\.com|google\.|wikipedia\.org|"
    r"dominos|pizza|kebap|döner|friseur|hairstyl|nagel|kosmetik|tattoo|"
    r"fahrschule|ferienwohnung|ferienhaus|camping|hotel|pension|gasthof|gasthaus)", re.I)


def domain(url: str) -> str:
    if not url:
        return ""
    url = url.strip().split(";")[0].strip()
    if not re.match(r"https?://", url, re.I):
        url = "http://" + url
    d = urlparse(url).netloc.lower().split(":")[0]
    return d[4:] if d.startswith("www.") else d


def _ist_firma(tags: dict, mit_laeden: bool) -> bool:
    if "office" in tags or "industrial" in tags or "craft" in tags or "company" in tags:
        return True
    if tags.get("man_made") == "works" or tags.get("landuse") == "industrial":
        return True
    if tags.get("building") in ("industrial", "office", "commercial", "warehouse", "manufacture"):
        return True
    am = tags.get("amenity")
    if am in BEHALTE_AMENITY:
        return True
    if am in AUSSCHLUSS_AMENITY:
        return False
    if "shop" in tags:
        return mit_laeden or tags.get("shop") in ("car", "agrarian", "trade", "wholesale", "truck",
                                                  "tractor", "machinery", "energy")
    if "tourism" in tags or "leisure" in tags or "healthcare" in tags or "sport" in tags:
        return False
    if am:
        return False
    return True  # z.B. nur name+website an einem Gebäude


def osm_firmen(lat, lon, radius_km, mit_laeden=False, log=print):
    r_m = int(radius_km * 1000)
    q = f"""[out:json][timeout:600];
(
  nwr["website"]["name"](around:{r_m},{lat},{lon});
  nwr["contact:website"]["name"](around:{r_m},{lat},{lon});
  nwr["url"]["name"](around:{r_m},{lat},{lon});
);
out center tags;"""
    import json
    import time
    data = None
    ende = time.time() + 40 * 60  # höchstens 40 min auf die Kartenserver warten, dann Ersatzliste
    for runde in range(3):
        for ep in OVERPASS:
            if time.time() > ende:
                break
            try:
                log(f"  Overpass-Abfrage ({radius_km:.0f} km Luftlinie) über {urlparse(ep).netloc} …")
                r = net.session().post(ep, data={"data": q}, timeout=(10, 400), headers=geo.OSM_HEADER)
                r.raise_for_status()
                data = r.json()
                if not data.get("elements"):
                    raise ValueError("leer")
                break
            except Exception as e:
                data = None
                log(f"  {urlparse(ep).netloc} fehlgeschlagen: {e.__class__.__name__}")
        if data is not None:
            break
        if runde < 2 and time.time() < ende:
            log("  Alle Kartenserver ausgelastet – neuer Versuch in 60 s")
            time.sleep(60)
    if data is None:
        try:
            with open(OSM_CACHE, encoding="utf-8") as f:
                cache = json.load(f)
            firmen = [x for x in cache["firmen"] if geo.luftlinie_km((lat, lon), (x["lat"], x["lon"])) <= radius_km]
            log(f"  OpenStreetMap nicht erreichbar – nutze gespeicherte Firmenliste vom {cache.get('stand')} "
                f"({len(firmen)} Unternehmen)")
            return firmen
        except Exception:
            log("  OpenStreetMap nicht erreichbar und keine gespeicherte Liste – nur Start-/eigene Liste.")
            return []
    firmen = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if not _ist_firma(tags, mit_laeden):
            continue
        web = tags.get("website") or tags.get("contact:website") or tags.get("url")
        la = el.get("lat") or el.get("center", {}).get("lat")
        lo = el.get("lon") or el.get("center", {}).get("lon")
        if not web or la is None:
            continue
        firmen.append({
            "name": tags.get("name", ""),
            "website": web.split(";")[0].strip(),
            "ort": tags.get("addr:city", ""),
            "lat": float(la), "lon": float(lo),
            "quelle": "OSM",
        })
    log(f"  {len(firmen)} Unternehmen mit Website in OSM gefunden")
    try:
        from datetime import date
        with open(OSM_CACHE, "w", encoding="utf-8") as f:
            json.dump({"stand": date.today().isoformat(), "firmen": firmen}, f, ensure_ascii=False)
    except Exception:
        pass
    return firmen


def startliste():
    out = []
    if os.path.exists(STARTLISTE):
        with open(STARTLISTE, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not row.get("website"):
                    continue
                out.append({"name": row["name"], "website": row["website"], "ort": row.get("ort", ""),
                            "lat": float(row["lat"]) if row.get("lat") else None,
                            "lon": float(row["lon"]) if row.get("lon") else None,
                            "quelle": "Startliste"})
    return out


def eigene_liste(pfad):
    """Eine Zeile pro Firma: 'Name; https://website.de' oder nur die URL."""
    out = []
    if pfad and os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if ";" in line:
                    name, web = [x.strip() for x in line.split(";", 1)]
                else:
                    name, web = domain(line), line
                out.append({"name": name, "website": web, "ort": "", "lat": None, "lon": None,
                            "quelle": "Eigene Liste"})
    return out


def sammle(start, minuten, mit_laeden=False, eigene=None, nur_eigene=False, log=print):
    radius = geo.max_luftlinie_km(minuten)
    roh = [] if nur_eigene else osm_firmen(start[0], start[1], radius, mit_laeden, log)
    roh += startliste() + eigene_liste(eigene)

    # Dedupe per Domain, Ketten raus
    nach_domain = {}
    for f in roh:
        d = domain(f["website"])
        if not d or "." not in d:
            continue
        if f["quelle"] == "OSM" and (KETTEN.search(d) or KETTEN.search(f["name"] or "")):
            continue
        f["domain"] = d
        alt = nach_domain.get(d)
        if alt is None or (alt["lat"] is None and f["lat"] is not None):
            nach_domain[d] = f
    firmen = list(nach_domain.values())

    # Fahrzeit für alle mit Koordinaten
    mit = [f for f in firmen if f["lat"] is not None]
    mit = [f for f in mit if geo.luftlinie_km(start, (f["lat"], f["lon"])) <= radius]
    log(f"  Berechne Fahrzeiten für {len(mit)} Standorte …")
    zeiten = geo.fahrzeiten(start, [(f["lat"], f["lon"]) for f in mit], log)
    for f, z in zip(mit, zeiten):
        f["fahrzeit"] = z
    ohne = [f for f in firmen if f["lat"] is None]
    for f in ohne:
        f["fahrzeit"] = None  # eigene Liste: immer prüfen
    ergebnis = [f for f in mit if f["fahrzeit"] is not None and f["fahrzeit"] <= minuten] + ohne
    log(f"  {len(ergebnis)} Unternehmen innerhalb {minuten} min (bzw. aus eigener Liste)")
    return ergebnis
