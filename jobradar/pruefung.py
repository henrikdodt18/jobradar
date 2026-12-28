"""Harte Prüfung jeder Stelle anhand des Anzeigentexts.

Eine Stelle bleibt nur drin, wenn
  * ein Studium verlangt wird (und nicht "Ausbildung ODER Studium" – das kann man auch mit Ausbildung machen),
  * sie für Berufseinsteiger offen ist: mehrjährige Erfahrung darf höchstens "von Vorteil" sein, kein Muss,
  * kein Versicherer / Finanzvertrieb dahintersteht,
  * kein Personalvermittler / Zeitarbeit / Personalberatung ausschreibt.
Stellen ohne lesbaren Anzeigentext können nicht geprüft werden -> Kategorie "Nicht prüfbar".
"""
import re

from . import profil

STUDIUM = re.compile(
    r"studium|studiengang|hochschul|universität|universitaet|\buni\b|bachelor|\bmaster\b|diplom\b|diplom-|dipl\.|"
    r"akademisch|absolvent|wirtschaftswissenschaftler|betriebswirt\b|graduate|university|degree", re.I)
AUSBILDUNG_ALTERNATIVE = re.compile(
    r"(ausbildung|lehre)[^.\n•;]{0,40}\b(oder|bzw\.?|/|und/oder)\b[^.\n•;]{0,40}studium|"
    r"studium[^.\n•;]{0,40}\b(oder|bzw\.?|/|und/oder)\b(?![^.\n•;]{0,30}vergleichbar)[^.\n•;]{0,60}(ausbildung|lehre)|"
    r"(ausbildung|lehre)\s*,\s*(ein|einem)?\s*[\w-]*\s*studium", re.I)
EINSTEIGER = re.compile(
    r"berufseinsteiger|berufsanfänger|berufseinstieg|einstiegsposition|absolvent|young professional|"
    r"graduate|junior|trainee|direkteinstieg|erste (berufs)?erfahrung|keine berufserfahrung|"
    r"auch ohne berufserfahrung|career starter|entry[- ]level", re.I)
ERFAHRUNG = re.compile(
    r"(mehrjährig|mehrjaehrig|langjährig|langjaehrig|einschlägig\w* (mehrjährig|berufserfahrung von)|"
    r"mindestens\s*(zwei|drei|vier|fünf|\d)|\b(\d{1,2})\s*\+?\s*(-\s*\d+\s*)?jahre?\b|several years|"
    r"\b\d{1,2}\+?\s*years)[^.\n•;]{0,80}(erfahrung|berufspraxis|experience|tätigkeit)|"
    r"(erfahrung|berufspraxis|experience)[^.\n•;]{0,40}(von\s*mindestens|von\s*\d|mehrere[rn]? jahre|"
    r"\d+\s*\+?\s*jahre|several years|\d+\+?\s*years)", re.I)
WEICH = re.compile(
    r"von vorteil|wünschenswert|wuenschenswert|idealerweise|ideal wäre|gerne|optional|kein muss|"
    r"nicht zwingend|nice to have|vorteilhaft|bestenfalls|im idealfall|ein plus|is a plus|preferred|"
    r"wäre schön|willkommen|sind hilfreich|ist hilfreich|erste", re.I)

VERSICHERUNG_FIRMA = re.compile(
    r"versicherung|assekuranz|insurance|signal iduna|\blvm\b|provinzial|allianz|\bergo\b|\baxa\b|debeka|"
    r"\bhuk\b|r\+v|\bvgh\b|generali|zurich|\bhdi\b|continentale|gothaer|nürnberger|barmenia|\bdevk\b|"
    r"alte leipziger|württembergische|\bwgv\b|concordia|\bvhv\b|öffentliche|swiss life|\bdvag\b|\bmlp\b|"
    r"\bovb\b|telis|krankenkasse|\baok\b|\bbkk\b|\bikk\b|\bkkh\b|barmer|\bdak\b|"
    r"finanzberatung|vermögensberat|bausparkasse|\bbhw\b|wüstenrot|schwäbisch hall", re.I)
VERSICHERUNG_TITEL = re.compile(r"versicherung|vermögensberat|finanzberat|finanzcoach|bausparen", re.I)

VERMITTLER_FIRMA = re.compile(
    r"personal(service|dienst|management|beratung|partner|vermittlung|leasing)|zeitarbeit|staffing|"
    r"recruit|headhunt|executive search|\bhays\b|randstad|adecco|manpower|orizon|\bdis ag\b|amadeus fire|"
    r"robert half|page personnel|michael page|gi group|tempton|persona service|jobactive|avanti|primegate|"
    r"eurojob|hinnenthal|gulp\b|solcom|etengo|westhouse|computer futures|sthree|darwin recruitment|"
    r"harvey nash|modis|akkodis|ferchau|brunel|expertum|bindan|piening|timepartner|start ?people|"
    r"trenkwalder|jobs in time|dekra arbeit|unique personal|consultnet|freelancermap|kienbaum|rundstedt|i-potentials|experteer|consulting\b.*\b(personal|hr)\b|"
    r"\bhr[- ]?(consult|partner|service|solutions)|talent(s|partner| solutions)|jobs?\s*gmbh|karriere\s*gmbh", re.I)
VERMITTLER_TEXT = re.compile(
    r"(für|im auftrag) (unseres|eines|unserer) (kunden|mandanten|klienten|auftraggeber)\b|"
    r"\bunser(e[mn]?)? (kunde|mandant|auftraggeber|klient)\b|"
    r"für unseren (kunden|mandanten),? (ein|eine|einen|einem|das|die|der|mit sitz)\b|"
    r"personalvermittlung|personaldienstleist|(?<!keine )arbeitnehmerüberlassung|"
    r"(?<!keine )arbeitnehmerueberlassung|direktvermittlung|headhunt|executive search|"
    r"im rahmen (der|einer) (arbeitnehmerüberlassung|personalvermittlung)", re.I)


# Firmenwebsites großer Gruppen listen auch Stellen an fernen Standorten (der Crawler kennt nur den
# Firmensitz). Steht ein klar ferner Ort im Titel oder Ortsfeld, fliegt die Stelle raus.
FERN = re.compile(
    r"\b(berlin|hamburg|münchen|muenchen|köln|koeln|düsseldorf|duesseldorf|duisburg|dortmund|"
    r"frankfurt|stuttgart|leipzig|dresden|hannover|bremen|nürnberg|mannheim|karlsruhe|mechernich|"
    r"magstadt|kassel|aachen|bonn|wien|zürich|amsterdam)\b", re.I)


# Seriöse Beratungen/Prüfungsgesellschaften: deren Texte erwähnen oft "Mandanten" oder eigene
# Personalberatungs-Sparten – das macht sie nicht zum Personalvermittler.
BERATUNG = re.compile(
    r"pricewaterhouse|\bpwc\b|kpmg|deloitte|ernst\s*&\s*young|\bey\b|\bbdo\b|baker tilly|grant thornton|forvis|"
    r"mazars|\brsm\b|ecovis|\bpkf\b|rödl|roedl|ebner stolz|warth|mckinsey|boston consulting|\bbcg\b|\bbain\b|"
    r"roland berger|oliver wyman|accenture|capgemini|simon[- ]kucher|horváth|horvath|porsche consulting|"
    r"schwerdtfeger|kpmg|dornbach|ETL\b", re.I)


KEINE_STELLE = re.compile(
    r"\?|^(what|how|why|career paths?|from |summer|mehr zu|zur bewerbung|flyer|stellen für|unser |unsere |"
    r"erfahre|lerne|entdecke|so |wie |warum |was |karriere »|traineeprogramm finden|traineejobs)|jobs verfügbar|"
    r"stories?$|erfahrungsbericht|interview mit", re.I)
INFOSEITE_URL = re.compile(r"/(en|en-[a-z]{2})/.*(career|karriere).*/(graduates?|students?|trainee-?program)|"
                           r"/(graduates|absolventen|berufseinstieg|einstiegsmoeglichkeiten|einstieg)/?$", re.I)
# Seiten eines Traineeprogramms sind echte Einstiegsangebote, auch ohne (m/w/d) im Titel
TRAINEE_PROGRAMM = re.compile(r"^(unser(e|en)?\s+)?(management[- ])?(trainee(s|ship|-?programm?e?|\s+program(me)?)?|"
                              r"graduate\s+program(me)?|einstiegsprogramm)\s*$", re.I)
BERICHT = re.compile(r"career|karriereweg|perspektive|perspective|direction|erfahrung|einblick|insight|"
                     r"story|stories|interview|^vom\s|^früher|\bzur führungskraft|blog|news|magazin|video|podcast|event|messe|tag der|webinar", re.I)
GENDER = re.compile(r"\([^)]*[mwdfx]\s*/\s*[mwdfx][^)]*\)|m/w/d|w/m/d|all genders?|\(gn\)|\(d\)|\(divers\)|\*in\b|:in\b|/in\b", re.I)
PRAKTIKUM = re.compile(r"praktik|werkstudent|working student|internship|\bintern\b|ausbildung zu|"
                       r"duales? studium|abschlussarbeit|bachelorand|masterand|thesis", re.I)


def _saetze(text):
    return re.split(r"(?<=[.!?])\s+|\n+|[••*]\s|;\s", text)


def pruefe(j):
    """Gibt (bestanden: bool|None, gruende: list[str]) zurück. None = nicht prüfbar."""
    firma = j.get("unternehmen") or ""
    titel = j.get("titel") or ""
    text = j.get("text") or ""
    gruende = []

    if KEINE_STELLE.search(titel) or (j.get("quelle") == "Firmenwebsite" and not GENDER.search(titel)
                                       and (len(titel.split()) < 2 or ":" in titel or BERICHT.search(titel))):
        return False, ["✗ keine Stellenanzeige (Artikel/Navigation)"]
    if PRAKTIKUM.search(titel):
        return False, ["✗ Praktikum/Werkstudent/Ausbildung"]
    if j.get("ort_raus"):
        return False, [j["ort_raus"]]
    if j.get("quelle") == "Firmenwebsite" and FERN.search(f"{titel} {j.get('ort') or ''}"):
        return False, ["✗ Standort außerhalb des Umkreises"]
    if VERSICHERUNG_FIRMA.search(firma) or VERSICHERUNG_TITEL.search(titel):
        return False, ["✗ Versicherung/Finanzvertrieb"]
    if j.get("ba_vermittler"):
        return False, ["✗ laut Arbeitsagentur private Arbeitsvermittlung/Zeitarbeit"]
    if VERMITTLER_FIRMA.search(firma) or (not BERATUNG.search(firma) and VERMITTLER_TEXT.search(text[:6000])):
        return False, ["✗ Personalvermittler/Zeitarbeit"]

    # Allgemeine Programm-/Infoseiten (z.B. englische "Graduates"-Seiten) sind keine konkrete Anzeige
    if (j.get("quelle") == "Firmenwebsite" and not GENDER.search(titel)
            and (INFOSEITE_URL.search(j.get("url") or "") or (len(text) < 300 and re.search(r"trainee|graduate|programm", titel, re.I)))):
        return False, ["✗ allgemeine Programmseite, keine konkrete aktuelle Stellenanzeige"]
    if len(text) < 300:
        return None, ["? Anzeigentext nicht lesbar – Studium/Erfahrung ungeprüft"]

    if not STUDIUM.search(text):
        return False, ["✗ kein Studium verlangt"]
    if AUSBILDUNG_ALTERNATIVE.search(text):
        return False, ["✗ Ausbildung reicht laut Anzeige"]
    gruende.append("✓ Studium verlangt")

    einsteiger = bool(EINSTEIGER.search(text) or EINSTEIGER.search(titel))
    for satz in _saetze(text):
        if re.search(r"\bsenior|als manager|\bmanager[- ]ebene|für die (position|rolle) als (senior|manager)", satz, re.I):
            continue  # Anforderungen für höhere Einstiegsstufen (z.B. "Als Senior Consultant …")
        if ERFAHRUNG.search(satz) and not WEICH.search(satz):
            if einsteiger:
                break  # Anzeige spricht ausdrücklich auch Einsteiger an
            return False, [f"✗ Erfahrung gefordert: „{satz.strip()[:110]}“"]
    gruende.append("✓ Berufseinsteiger ausdrücklich willkommen" if einsteiger
                   else "✓ keine mehrjährige Erfahrung gefordert")
    return True, gruende


def anwenden(jobs, log=print):
    stat = {"bestanden": 0, "raus": 0, "ungeprueft": 0}
    for j in jobs:
        if j.get("score", 0) < 20:  # thematisch ohnehin unpassend – nicht weiter prüfen
            continue
        ok, gruende = pruefe(j)
        j["pruefung"] = " · ".join(gruende)
        if ok is None:
            j["kategorie"] = "Nicht prüfbar"
            stat["ungeprueft"] += 1
        elif ok is False:
            j["kategorie"] = "Aussortiert"
            stat["raus"] += 1
        else:
            if "Einsteiger" in gruende[-1]:
                j["score"] += 15
            if j.get("ki_passung") is None:
                j["kategorie"] = ("Top-Match" if j["score"] >= profil.SCHWELLE_TOP else
                                  "Interessant" if j["score"] >= profil.SCHWELLE_INTERESSANT else "Vielleicht")
            stat["bestanden"] += 1
    log(f"  Prüfung: {stat['bestanden']} bestanden, {stat['raus']} aussortiert, "
        f"{stat['ungeprueft']} ohne lesbaren Text")
    return stat
