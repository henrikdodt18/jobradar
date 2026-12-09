"""Geocoding (Nominatim/OSM) und Fahrzeiten (OSRM). Fallback: Luftlinie x Umwegfaktor."""
import math
import time

from . import net

NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/table/v1/driving/"


def geocode(ort: str):
    r = net.get(NOMINATIM, params={"q": ort, "format": "json", "limit": 1, "countrycodes": "de"},
                timeout=20)
    r.raise_for_status()
    data = r.json()
    if not data:
        raise ValueError(f"Ort '{ort}' nicht gefunden")
    return float(data[0]["lat"]), float(data[0]["lon"])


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
                r = net.get(OSRM + coords, params={"sources": "0", "annotations": "duration"},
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
