"""Geocoding (Nominatim/OSM) und Fahrzeiten (OSRM). Fallback: Luftlinie x Umwegfaktor."""
import math
import time

from . import net

NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/table/v1/driving/"


OSM_HEADER = {"User-Agent": "JobRadar/1.0 (+https://github.com/henrikdodt18/jobradar)"}
PHOTON = "https://photon.komoot.io/api/"
BEKANNT = {  # Notfall, falls kein Geocoder erreichbar ist
    "ostercappeln": (52.3520, 8.2270), "osnabrück": (52.2799, 8.0472), "osnabrueck": (52.2799, 8.0472),
    "bramsche": (52.4084, 7.9726), "melle": (52.2036, 8.3386), "bad essen": (52.3216, 8.3400),
    "bohmte": (52.3667, 8.3167), "damme": (52.5217, 8.1977), "wallenhorst": (52.35, 8.0167),
    "belm": (52.30, 8.13), "bissendorf": (52.2333, 8.1667), "georgsmarienhütte": (52.2017, 8.0450),
}


def geocode(ort: str):
    """Ort -> (lat, lon). Akzeptiert auch '52.35, 8.22'."""
    import re
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*[,; ]\s*(-?\d+(?:\.\d+)?)\s*$", ort)
    if m:
        return float(m.group(1)), float(m.group(2))
    try:
        r = net.get(NOMINATIM, headers=OSM_HEADER, timeout=20,
                    params={"q": ort, "format": "json", "limit": 1, "countrycodes": "de"})
        data = r.json()
        if data:
            return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception:
        pass
    try:
        r = net.get(PHOTON, headers=OSM_HEADER, timeout=20, params={"q": ort + ", Deutschland", "limit": 1})
        feats = r.json().get("features", [])
        if feats:
            lon, lat = feats[0]["geometry"]["coordinates"]
            return float(lat), float(lon)
    except Exception:
        pass
    if ort.strip().lower() in BEKANNT:
        return BEKANNT[ort.strip().lower()]
    raise ValueError(f"Ort '{ort}' nicht gefunden – alternativ Koordinaten eingeben, z.B. '52.35, 8.22'")


def luftlinie_km(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    d = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(d))


def schaetze_minuten(a, b):
    """Grobe Schätzung ohne Routing: Straßenweg ~1,3 x Luftlinie bei ~70 km/h Schnitt, +5 min."""
    return luftlinie_km(a, b) * 1.3 / 70 * 60 + 5


def max_luftlinie_km(minuten):
    """Großzügige Vorauswahl-Grenze (Autobahn-Strecken können weit reichen)."""
    return minuten * 1.35


def fahrzeiten(start, ziele, log=print):
    """Fahrzeit in Minuten von start zu jedem Ziel (Liste von (lat, lon)).
    Nutzt den öffentlichen OSRM-Server in Paketen; bei Fehlern Schätzung."""
    ergebnis = [None] * len(ziele)
    paket = 90
    osrm_ok = True
    for i in range(0, len(ziele), paket):
        teil = ziele[i:i + paket]
        if osrm_ok:
            coords = ";".join([f"{start[1]:.5f},{start[0]:.5f}"] +
                              [f"{lon:.5f},{lat:.5f}" for lat, lon in teil])
            try:
                r = net.get(OSRM + coords, headers=OSM_HEADER, params={"sources": "0", "annotations": "duration"},
                            timeout=40)
                r.raise_for_status()
                dur = r.json()["durations"][0][1:]
                for j, d in enumerate(dur):
                    ergebnis[i + j] = round(d / 60, 1) if d is not None else None
                time.sleep(1.0)  # Fair-Use des Demo-Servers
                continue
            except Exception as e:
                log(f"  OSRM nicht verfügbar ({e.__class__.__name__}) – nutze Schätzung")
                osrm_ok = False
        for j, z in enumerate(teil):
            ergebnis[i + j] = round(schaetze_minuten(start, z), 1)
    for k, z in enumerate(ziele):
        if ergebnis[k] is None:
            ergebnis[k] = round(schaetze_minuten(start, z), 1)
    return ergebnis
