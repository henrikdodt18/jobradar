"""Durchsucht eine Firmenwebsite: findet Karriereseite(n) und liest Stellenanzeigen aus.

Erkennt:
  * JSON-LD "JobPosting" (Google-for-Jobs-Markup, nutzen sehr viele Seiten)
  * Bewerbermanagement-Systeme: Personio, Softgarden, Recruitee, Greenhouse, Lever,
    SmartRecruiters, JOIN, d.vinci, rexx, Onlyfy/Prescreen, Workday, SuccessFactors, concludis …
  * Klassische Stellenlisten: Links/Überschriften mit (m/w/d), (w/m/d), (all genders) …
"""
import json
import re
import time
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from . import net

KARRIERE_RX = re.compile(
    r"karriere|career|jobs?\b|jobs/|stellen|stellenangebot|stellenmarkt|offene[-_ ]?stellen|"
    r"jobb[öo]rse|arbeiten[-_ ]bei|work[-_ ]with|join[-_ ]us|bewerb|vacanc|ausschreibung|"
    r"jobportal|jobangebot|team[-_ ]werden|wir[-_ ]suchen", re.I)
GENDER_RX = re.compile(
    r"\((?:[mwdfxi]\s*[/|,]\s*){1,3}[mwdfxi]\)|\((?:all genders?|alle geschlechter|gn\*?|mwd|wmd|m/w/d|d/m/w)\)|"
    r"\b(?:m|w|d)/(?:m|w|d)/(?:m|w|d)\b|\(\*\)|\(w\|m\|d\)", re.I)
ATS_RX = re.compile(
    r"jobs\.personio\.(de|com)|softgarden\.io|recruitee\.com|greenhouse\.io|lever\.co|"
    r"smartrecruiters\.com|join\.com/companies|dvinci-hr\.com|dvinci\.de|rexx-systems\.com|"
    r"onlyfy\.jobs|prescreen\.io|myworkdayjobs\.com|successfactors|jobs\.sap\.com|concludis\.de|"
    r"umantis\.com|haufe\.com/.*umantis|kenjo\.io|jobbase\.io|bite\.de|perbility|"
    r"career\.[a-z0-9-]+\.[a-z]+|karriere\.[a-z0-9-]+\.[a-z]+|jobs\.[a-z0-9-]+\.[a-z]+|"
    r"jobs\.b-ite\.com|ohws\.prospective\.ch|pi-asp\.de|jobextra|hrworks|zvoove|coveto|"
    r"rexx|mein-check-in|talentlink|taleo\.net|icims\.com|eightfold\.ai|avature\.net", re.I)
UNSINN_RX = re.compile(
    r"^(jobs?|karriere|stellenangebote|bewerben|mehr( erfahren)?|details|zur stelle|"
    r"jetzt bewerben|initiativbewerbung.*|alle stellen.*|weiterlesen)$", re.I)
TITEL_HINT_RX = re.compile(
    r"manager|referent|assistent|assistant|develop|sales|vertrieb|account|controller|trainee|"
    r"specialist|spezialist|consultant|berater|kaufm|koordinator|leiter|head|engineer|ingenieur|"
    r"sachbearbeit|mitarbeiter|analyst|projekt|produkt|marketing|einkauf|buyer|officer|"
    r"\(m/|\(w/|\(d/", re.I)

# Links auf Jobbörsen-Empfehlungen ("ähnliche Jobs") sind Stellen anderer Firmen
FREMD_RX = re.compile(r"get-in-it\.de|related[_-]?jobs|aehnliche|ähnliche|similar[_-]?jobs|"
                      r"job-treff\.de|stellenanzeigen\.de|jobs\.de/|meinestadt\.de|yourfirm\.de|stepstone\.de|indeed\.|monster\.de|kimeta\.de|jobware\.de", re.I)

MAX_SEITEN = 8
ZEITBUDGET = 75  # Sekunden pro Website, damit hängende Seiten den Lauf nicht bremsen
RATE_PFADE = ["/karriere", "/jobs", "/de/karriere", "/career", "/careers", "/stellenangebote",
              "/de/jobs", "/unternehmen/karriere"]


def _abs(base, href):
    if not href or href.startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    return urljoin(base, href).split("#")[0]


def _gleiche_firma(url, dom):
    host = (urlparse(url).hostname or "").lower()
    return host == dom or host.endswith("." + dom)


RAUSCH_RX = re.compile(
    r"\s*(jetzt bewerben|mehr erfahren|zur stelle|details ansehen|weiterlesen|apply now|"
    r"\d{1,2}\s+\w{3},?\s+\d{4}|\d{1,2}\.\d{1,2}\.\d{2,4}|\d{4}-\d{2}-\d{2}).*$", re.I)


def _sauber(t):
    t = re.sub(r"\s+", " ", t or "").strip(" -–|•·\u200b")
    m = GENDER_RX.search(t)
    if m and len(t) - m.end() > 25:  # Titel endet meist mit (m/w/d) – Rest ist Ort/Datum/Teaser
        t = t[:m.end()]
    t = RAUSCH_RX.sub("", t).strip(" -–|•·,")
    return t[:180]


def _jsonld_jobs(soup, seite):
    out = []
    for s in soup.find_all("script", type=lambda x: x and "ld+json" in x):
        try:
            data = json.loads(s.string or s.get_text() or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list):
                stack.extend(d)
                continue
            if not isinstance(d, dict):
                continue
            if "@graph" in d:
                stack.extend(d["@graph"] if isinstance(d["@graph"], list) else [d["@graph"]])
            typ = d.get("@type")
            if typ == "JobPosting" or (isinstance(typ, list) and "JobPosting" in typ):
                ort = ""
                loc = d.get("jobLocation")
                loc = loc[0] if isinstance(loc, list) and loc else loc
                if isinstance(loc, dict):
                    adr = loc.get("address") or {}
                    if isinstance(adr, dict):
                        ort = adr.get("addressLocality", "") or ""
                beschr = BeautifulSoup(str(d.get("description", "")), "lxml").get_text(" ")[:3000]
                out.append({"titel": _sauber(d.get("title", "")), "url": d.get("url") or seite,
                            "ort": ort, "text": beschr, "datum": str(d.get("datePosted", ""))[:10]})
    return out


def _link_jobs(soup, seite, ist_karriereseite):
    out = []
    for a in soup.find_all("a", href=True):
        text = _sauber(a.get_text(" "))
        if not (6 <= len(text) <= 160) or UNSINN_RX.match(text):
            continue
        href = _abs(seite, a["href"])
        if not href:
            continue
        if GENDER_RX.search(text) or (ist_karriereseite and TITEL_HINT_RX.search(text)
                                       and KARRIERE_RX.search(href) and len(text.split()) <= 12):
            out.append({"titel": text, "url": href, "ort": "", "text": "", "datum": ""})
    # Überschriften mit (m/w/d) ohne Link (z.B. Akkordeons)
    for h in soup.find_all(["h2", "h3", "h4", "h5", "strong"]):
        text = _sauber(h.get_text(" "))
        if 6 <= len(text) <= 160 and GENDER_RX.search(text):
            a = h.find_parent("a") or h.find("a")
            url = _abs(seite, a["href"]) if a and a.get("href") else seite
            out.append({"titel": text, "url": url or seite, "ort": "", "text": "", "datum": ""})
    return out


# ---------- Bewerbermanagement-Systeme mit offenen Schnittstellen ----------

def _ats_api(url):
    """Liefert Jobs direkt aus der ATS-Schnittstelle, falls erkannt. None = nicht zuständig."""
    p = urlparse(url)
    host = p.netloc.lower()
    try:
        if "jobs.personio." in host:
            sub = host.split(".jobs.personio.")[0]
            tld = host.rsplit(".", 1)[-1]
            r = net.get(f"https://{sub}.jobs.personio.{tld}/xml?language=de")
            soup = BeautifulSoup(r.content, "xml")
            jobs = []
            for pos in soup.find_all("position"):
                jid = pos.find("id").text if pos.find("id") else ""
                jobs.append({"titel": _sauber(pos.find("name").text if pos.find("name") else ""),
                             "url": f"https://{sub}.jobs.personio.{tld}/job/{jid}",
                             "ort": pos.find("office").text if pos.find("office") else "",
                             "text": BeautifulSoup(" ".join(v.text for v in pos.find_all("value")), "lxml").get_text(" ")[:3000],
                             "datum": (pos.find("createdAt").text[:10] if pos.find("createdAt") else "")})
            return jobs
        if host.endswith("softgarden.io") or host.endswith("softgarden.de"):
            r = net.get(f"https://{host}/jobs.feed.json")
            d = r.json()
            items = d.get("dataFeedElement") or d.get("items") or [] if isinstance(d, dict) else d
            jobs = []
            for el in items:
                it = el.get("item", el) if isinstance(el, dict) else {}
                titel = it.get("title") or it.get("name") or ""
                if not titel:
                    continue
                ort = it.get("jobLocation") or {}
                if isinstance(ort, list):
                    ort = ort[0] if ort else {}
                ort = ((ort.get("address") or {}).get("addressLocality", "")
                       if isinstance(ort, dict) else "")
                jobs.append({"titel": _sauber(titel), "url": it.get("url") or el.get("url") or url,
                             "ort": ort,
                             "text": BeautifulSoup(it.get("description") or "", "lxml").get_text(" ")[:6000],
                             "datum": (it.get("datePosted") or "")[:10]})
            return jobs
        if host.endswith("recruitee.com"):
            sub = host.split(".")[0]
            r = net.get(f"https://{sub}.recruitee.com/api/offers/")
            return [{"titel": o["title"], "url": o.get("careers_url", url), "ort": o.get("city", ""),
                     "text": BeautifulSoup(o.get("description", ""), "lxml").get_text(" ")[:3000],
                     "datum": (o.get("published_at") or "")[:10]} for o in r.json().get("offers", [])]
        if "greenhouse.io" in host:
            m = re.search(r"greenhouse\.io/(?:embed/job_board\?for=)?([\w-]+)", url)
            if m:
                r = net.get(f"https://boards-api.greenhouse.io/v1/boards/{m.group(1)}/jobs")
                return [{"titel": j["title"], "url": j["absolute_url"],
                         "ort": (j.get("location") or {}).get("name", ""), "text": "",
                         "datum": j.get("updated_at", "")[:10]} for j in r.json().get("jobs", [])]
        if host.endswith("lever.co"):
            comp = p.path.strip("/").split("/")[0]
            if comp:
                r = net.get(f"https://api.lever.co/v0/postings/{comp}?mode=json")
                return [{"titel": j["text"], "url": j["hostedUrl"],
                         "ort": (j.get("categories") or {}).get("location", ""),
                         "text": j.get("descriptionPlain", "")[:3000], "datum": ""} for j in r.json()]
        if "smartrecruiters.com" in host:
            comp = p.path.strip("/").split("/")[0]
            if comp:
                r = net.get(f"https://api.smartrecruiters.com/v1/companies/{comp}/postings?limit=100")
                return [{"titel": j["name"],
                         "url": f"https://jobs.smartrecruiters.com/{comp}/{j['id']}",
                         "ort": (j.get("location") or {}).get("city", ""), "text": "",
                         "datum": j.get("releasedDate", "")[:10]} for j in r.json().get("content", [])]
    except Exception:
        return []
    return None


def crawl_firma(firma, log=None):
    """firma: dict mit website, domain, name. Gibt Liste von Job-Dicts zurück."""
    start = firma["website"]
    if not re.match(r"https?://", start, re.I):
        start = "https://" + start
    dom = firma["domain"]
    besucht, jobs = set(), []
    warteschlange = [(start, 0, False)]
    karriere_gefunden = False
    rate_versucht = False
    k_urls = []  # Karriereseiten für den Browser-Durchgang

    t0 = time.time()
    while warteschlange and len(besucht) < MAX_SEITEN and time.time() - t0 < ZEITBUDGET:
        url, tiefe, ist_k = warteschlange.pop(0)
        if url in besucht:
            continue
        besucht.add(url)

        api = _ats_api(url)
        if api is not None:
            jobs += api
            if not api:  # Schnittstelle leer/gesperrt -> im Browser versuchen
                k_urls.append(url)
            continue
        if not net.erlaubt(url):
            continue
        try:
            r = net.get(url)
        except Exception:
            if tiefe == 0 and url.startswith("https://"):
                warteschlange.insert(0, ("http://" + url[8:], 0, False))
            continue
        if r.status_code >= 400 or "html" not in r.headers.get("content-type", "html"):
            continue
        final = r.url
        if tiefe == 0:
            # Redirect auf neue Domain (z.B. Markenwechsel) mitnehmen
            neu = (urlparse(final).hostname or "").lower().removeprefix("www.")
            if neu and neu != dom:
                dom = neu
        soup = BeautifulSoup(r.content, "lxml")
        ist_k = ist_k or bool(KARRIERE_RX.search(final))
        if ist_k:
            k_urls.append(final)
        jobs += _jsonld_jobs(soup, final)
        jobs += _link_jobs(soup, final, ist_k)

        # iframes (eingebettete Jobbörsen)
        kandidaten = []
        for fr in soup.find_all("iframe", src=True):
            src = _abs(final, fr["src"])
            if src and (ATS_RX.search(src) or KARRIERE_RX.search(src)):
                kandidaten.append((src, 3))
        for a in soup.find_all("a", href=True):
            href = _abs(final, a["href"])
            if not href:
                continue
            text = _sauber(a.get_text(" "))
            if ATS_RX.search(href) and not href.endswith((".pdf", ".jpg", ".png")):
                kandidaten.append((href, 3))
            elif _gleiche_firma(href, dom) and (KARRIERE_RX.search(href) or KARRIERE_RX.search(text)):
                if not GENDER_RX.search(text) and not re.search(r"\.(pdf|jpg|png|zip|docx?)$", href, re.I):
                    kandidaten.append((href, 2 if KARRIERE_RX.search(href) else 1))
        if kandidaten:
            karriere_gefunden = True
        kandidaten.sort(key=lambda x: -x[1])
        if tiefe < 2:
            for href, _ in kandidaten[:6]:
                if href not in besucht:
                    warteschlange.append((href, tiefe + 1, True))
        if tiefe == 0 and not karriere_gefunden and not rate_versucht:
            rate_versucht = True
            basis = f"{urlparse(final).scheme}://{urlparse(final).netloc}"
            for pfad in RATE_PFADE[:4]:
                warteschlange.append((basis + pfad, 1, True))

    # Duplikate raus
    gesehen, eindeutig = set(), []
    for j in jobs:
        if FREMD_RX.search(j.get("url") or ""):
            continue
        key = re.sub(r"\W+", "", j["titel"].lower())
        if len(key) < 5 or key in gesehen:
            continue
        gesehen.add(key)
        j["unternehmen"] = firma.get("name") or dom
        j["domain"] = firma["domain"]
        j["fahrzeit"] = firma.get("fahrzeit")
        j["quelle"] = "Firmenwebsite"
        j["firmen_ort"] = firma.get("ort", "")
        eindeutig.append(j)
    firma["_k_urls"] = list(dict.fromkeys(k_urls))[:5]
    firma["_n_jobs"] = len(eindeutig)
    return eindeutig, len(besucht), karriere_gefunden


def fertigstellen(firma, jobs):
    """Gleiche Nachbearbeitung für Browser-Funde wie in crawl_firma."""
    gesehen, out = set(), []
    for j in jobs:
        if FREMD_RX.search(j.get("url") or ""):
            continue
        j["titel"] = _sauber(j.get("titel", ""))
        key = re.sub(r"\W+", "", j["titel"].lower())
        if len(key) < 5 or key in gesehen:
            continue
        gesehen.add(key)
        j["unternehmen"] = firma.get("name") or firma["domain"]
        j["domain"] = firma["domain"]
        j["fahrzeit"] = firma.get("fahrzeit")
        j["quelle"] = "Firmenwebsite"
        j["firmen_ort"] = firma.get("ort", "")
        out.append(j)
    return out
