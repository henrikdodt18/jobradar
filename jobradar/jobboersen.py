"""Jobbörsen.

* Bundesagentur für Arbeit (offizielle, frei nutzbare Schnittstelle) – größte Jobbörse
  Deutschlands; enthält auch sehr viele Anzeigen, die auf StepStone/Indeed laufen.
* StepStone, Indeed, LinkedIn, XING verbieten automatisches Auslesen in ihren Nutzungs-
  bedingungen und blocken Bots. Dafür baut JobRadar fertige Such-Links (1 Klick).
"""
import base64
import re
from urllib.parse import quote_plus

from . import geo, net

BA_ENDPUNKTE = [
    "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs",
    "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs",
]
BA_HEADER = {"X-API-Key": "jobboerse-jobsuche"}
BA_DETAIL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/"

# Breite Zusatzsuchen: die BA-Suche findet nur, was im Titel/Beruf steht. Mit diesen Begriffen
# (je bis zu 10 Seiten à 100) wird praktisch jede akademische Büro-/Vertriebsstelle erfasst;
# die Auswahl macht danach die Bewertung + Prüfung des Anzeigentexts.
BA_BREIT = ["Referent", "Assistent", "Assistenz", "Gesellschafter", "Vorstand", "Junior",
            "Berufseinsteiger", "Absolvent", "Trainee", "Vertrieb", "Sales", "Business Development",
            "Manager", "Betriebswirt", "Wirtschaftswissenschaften", "Bachelor", "Account Manager",
            "Export", "International"]


def ba_suche(begriff, ort, umkreis_km, tage=60, log=print, max_seiten=5):
    jobs = []
    for ep in BA_ENDPUNKTE:
        jobs = []
        try:
            for seite in range(1, max_seiten + 1):
                r = net.get(ep, headers=BA_HEADER, timeout=25, params={
                    "was": begriff, "wo": ort, "umkreis": int(umkreis_km),
                    "angebotsart": 1, "veroeffentlichtseit": tage, "size": 100, "page": seite})
                r.raise_for_status()
                data = r.json()
                liste = data.get("ergebnisliste") or data.get("stellenangebote") or []
                for s in liste:
                    jobs.append(_ba_eintrag(s))
                if len(liste) < 100 or seite * 100 >= int(data.get("maxErgebnisse", 0) or 0):
                    break
            return jobs
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", "")
            log(f"  Arbeitsagentur ({ep.rsplit('/', 2)[-2]}) Fehler bei '{begriff}': {e.__class__.__name__} {code}")
            continue
    return jobs


def _ba_eintrag(s):
    """Versteht das neue (v6) und das alte (v4) Antwortformat."""
    if "stellenangebotsTitel" in s or "stellenlokationen" in s:
        lok = (s.get("stellenlokationen") or [{}])[0]
        adr = lok.get("adresse") or {}
        ref = s.get("referenznummer", "")
        return {
            "titel": s.get("stellenangebotsTitel") or s.get("hauptberuf", ""),
            "unternehmen": s.get("firma", ""), "ort": adr.get("ort", ""),
            "lat": lok.get("breite"), "lon": lok.get("laenge"),
            "url": s.get("externeUrl") or f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}",
            "datum": (s.get("datumErsteVeroeffentlichung") or "")[:10],
            "text": " ".join(s.get("alleBerufe") or []), "quelle": "Arbeitsagentur", "domain": "",
            "ba_ref": ref,
        }
    ao = s.get("arbeitsort") or {}
    ko = ao.get("koordinaten") or {}
    return {
        "titel": s.get("titel") or s.get("beruf", ""), "unternehmen": s.get("arbeitgeber", ""),
        "ort": ao.get("ort", ""), "lat": ko.get("lat"), "lon": ko.get("lon"),
        "url": s.get("externeUrl") or f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{s.get('refnr')}",
        "datum": (s.get("aktuelleVeroeffentlichungsdatum") or "")[:10],
        "text": s.get("beruf", ""), "quelle": "Arbeitsagentur", "domain": "",
        "ba_ref": s.get("refnr", ""),
    }


def ba_detail(ref):
    """Volltext der Anzeige bei der Arbeitsagentur (Aufgaben, Anforderungen)."""
    if not ref:
        return ""
    try:
        r = net.get(BA_DETAIL + base64.b64encode(ref.encode()).decode(), headers=BA_HEADER, max_sekunden=15)
        if r.status_code >= 400:
            return ""
        d = r.json()
        teile = [d.get("stellenangebotsTitel") or d.get("titel") or "",
                 d.get("stellenangebotsBeschreibung") or d.get("stellenbeschreibung") or ""]
        return re.sub(r"\s+", " ", " ".join(teile)).strip()[:8000]
    except Exception:
        return ""


def ba_alle(begriffe, ort, start, minuten, log=print):
    umkreis = min(200, geo.max_luftlinie_km(minuten))
    alle, gesehen = [], set()
    liste = [(b, 5) for b in begriffe] + [(b, 10) for b in BA_BREIT if b not in begriffe]
    for b, seiten in liste:
        treffer = ba_suche(b, ort, umkreis, log=log, max_seiten=seiten)
        neu = 0
        for j in treffer:
            k = (j["titel"].lower(), j["unternehmen"].lower(), j["ort"].lower())
            if k in gesehen:
                continue
            gesehen.add(k)
            alle.append(j)
            neu += 1
        log(f"  Arbeitsagentur '{b}': {len(treffer)} Treffer, {neu} neu")
    mit = [j for j in alle if j["lat"] and j["lon"]]
    zeiten = geo.fahrzeiten(start, [(j["lat"], j["lon"]) for j in mit], log) if mit else []
    for j, z in zip(mit, zeiten):
        j["fahrzeit"] = z
    for j in alle:
        j.setdefault("fahrzeit", None)
    return [j for j in alle if j["fahrzeit"] is None or j["fahrzeit"] <= minuten]


def such_links(begriffe, ort, umkreis_km):
    """Fertige Links für Portale, die man nicht automatisch auslesen darf."""
    r = int(umkreis_km)
    std_radius = min([5, 10, 15, 20, 25, 30, 40, 50, 75, 100], key=lambda x: abs(x - r))
    links = []
    for b in begriffe:
        q = quote_plus(b)
        o = quote_plus(ort)
        links.append({
            "begriff": b,
            "StepStone": f"https://www.stepstone.de/jobs/{quote_plus(b.replace(' ', '-').lower())}/in-{quote_plus(ort.lower())}?radius={std_radius}",
            "Indeed": f"https://de.indeed.com/jobs?q={q}&l={o}&radius={std_radius}",
            "LinkedIn": f"https://www.linkedin.com/jobs/search/?keywords={q}&location={o}&distance={min(100, r * 0.62):.0f}",
            "XING": f"https://www.xing.com/jobs/search?keywords={q}&location={o}&radius={std_radius}",
        })
    return links
