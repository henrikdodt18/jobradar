"""Suchprofil: Was passt zu Henrik? Hier kannst du Begriffe und Gewichte anpassen.

Score-Logik: Jeder Treffer im Stellentitel (und schwächer in der Beschreibung)
addiert/subtrahiert Punkte. >= 60 = Top-Match, >= 30 = Interessant.
"""

# Standard-Suchbegriffe für die Jobbörse der Bundesagentur für Arbeit
# (dort laufen auch viele Anzeigen auf, die auf StepStone, Indeed & Co. stehen).
SUCHBEGRIFFE = [
    "Business Development",
    "Business Developer",
    "New Business",
    "Sales Development",
    "Sales Manager",
    "Sales Representative",
    "Key Account Manager",
    "Vertriebsmanager",
    "Strategischer Vertrieb",
    "Vertrieb International",
    "Export Manager",
    "Area Sales Manager",
    "Referent Geschäftsführung",
    "Assistent der Geschäftsführung",
    "Vorstandsreferent",
    "Referent Unternehmensentwicklung",
    "Unternehmensentwicklung",
    "Corporate Development",
    "Strategie",
    "Inhouse Consultant",
    "Trainee",
    "Traineeprogramm",
    "Management Trainee",
    "Trainee Vertrieb",
    "Trainee Sales",
    "Trainee Marketing",
    "Trainee Controlling",
    "Trainee Finance",
    "Trainee Einkauf",
    "Trainee Business Development",
    "Graduate Program",
    "Direkteinstieg",
    "Produktmanager",
    "Marketing Manager",
    "Projektmanager Vertrieb",
    "Sales Operations",
    "Market Intelligence",
    "Channel Manager",
    "Händlerentwicklung",
    "Partner Manager",
    # Beratung (Big Four und andere Unternehmensberatungen)
    "Consultant",
    "Unternehmensberatung",
    "Unternehmensberater",
    "Management Consultant",
    "Strategy Consultant",
    "Strategieberatung",
    "Business Consultant",
    "Junior Consultant",
    # Private Equity, M&A, Corporate Finance
    "Private Equity",
    "M&A",
    "Mergers Acquisitions",
    "Transaction Services",
    "Deal Advisory",
    "Corporate Finance",
    "Beteiligungsmanagement",
    "Investment Manager",
    "Investment Analyst",
    "Unternehmensbewertung",
    "Associate",
]

# (Regex, Punkte) – geprüft im TITEL. Kleinschreibung, Umlaute bleiben.
TITEL_GEWICHTE = [
    # Kern: Business Development / strategischer Vertrieb
    (r"business\s*develop", 60),
    (r"new\s*business", 45),
    (r"sales\s*develop", 50),
    (r"geschäftsentwicklung|geschaeftsentwicklung", 55),
    (r"corporate\s*develop|unternehmensentwicklung|strategische?\s*entwicklung", 55),
    (r"strateg", 30),
    (r"market\s*develop|marktentwicklung|markterschlie", 45),
    (r"channel\s*manag|partner\s*manag|händler(netz|entwicklung|betreu)|dealer\s*(develop|manag)", 40),
    (r"key\s*account|kam\b", 35),
    (r"sales\s*(manager|representative|specialist|executive|operations|excellence)", 35),
    (r"area\s*sales|regional\s*sales|export|international(e|er|es)?\s*(vertrieb|sales)|global\s*sales", 35),
    (r"vertriebs(manager|ingenieur|referent|controller|projekt|strateg|entwickl|innendienst international)", 30),
    (r"vertrieb|\bsales\b", 15),
    # Tätigkeiten, die man auch mit einer Ausbildung machen kann -> passen nicht zum Bildungsweg
    (r"innendienst|inside\s*sales|sales\s*support|sachbearbeit|auftragsabwicklung|disponent|"
     r"kundenservice|customer\s*service|vertriebsassist|bürokauf|kaufm(ä|a)nnische?r?\s*(mitarbeit|angestellt)", -40),
    # Nah an der Leitung
    (r"referent(in)?\b.*(geschäftsführ|geschaeftsfuehr|vorstand|leitung|inhaber|gesellschafter|ceo|cfo|coo)", 60),
    (r"(assistent|assistenz|assistant).*(geschäftsführ|geschaeftsfuehr|vorstand|ceo|leitung|gesellschafter|management)", 55),
    (r"vorstandsreferent|executive\s*assistant|office\s*of\s*the\s*ceo|chief\s*of\s*staff|stabsstelle", 55),
    (r"\breferent", 25),
    (r"inhouse\s*consult|in-house\s*consult|interne?r?\s*berat", 45),
    (r"trainee|young\s*professional|graduate|einstiegsprogramm|direkteinstieg", 55),
    # Trainee in fachfremden Bereichen (Pflege, Technik, Bau …) passt nicht
    (r"trainee.*(pflege|einrichtungsleitung|geo-|\bgeo\b|produktion|production|technik|technical|engineering|"
     r"\bit\b|software|bau|handwerk|gastronomie|hotel|filial|markt(leit|manag)|store|einzelhandel|retail serv)|"
     r"(pflege|geo|production|produktions|technik|it)[- ]?trainee", -45),
    (r"produktmanag|product\s*manag|portfolio\s*manag", 25),
    (r"marketing\s*manag|produktmarketing|product\s*marketing", 15),
    (r"projektmanag|project\s*manag|pmo", 15),
    (r"market\s*intelligence|marktanalys|marktforsch|competitive", 30),
    # Beratung: Management-/Strategie-/Unternehmensberatung (IT-/SAP-Berater siehe Abwertung unten)
    (r"(?<!inhouse )(?<!in-house )(?<!it-inhouse )consultant|consulting|unternehmensberat|managementberat|"
     r"strategieberat|business\s*analyst|transformation", 40),
    # IT-/SAP-Beratung passt nicht zum Profil (egal ob "SAP Consultant" oder "Consultant SAP")
    (r"\bsap\b|s/4|hana\b|azure|m365|microsoft|dynamics\s*365|power\s*(bi|platform)|infor\b|java\b|low\s*code|"
     r"netzwerk|network|firewall|cyber|security|informationssicherheit|isms\b|cloud|\bit[\s-]|crm\b|erp\b|"
     r"salesforce|datenschutz|devops|software", -30),
    # Steuer-/Prüfungsberatung: nur mit Deal-/M&A-Bezug interessant (der bekommt oben +50)
    (r"steuer|\btax\b|transfer\s*pricing|audit|wirtschaftsprüf|prüfungsassist", -15),
    # Private Equity, M&A, Corporate Finance, Beteiligungen
    (r"private\s*equity|\bdeals?\b|venture\s*capital|\bm\s*&\s*a\b|mergers|transaction|deal\s*advisory|"
     r"financial\s*advisory|corporate\s*finance|beteiligungs|unternehmensbewertung|valuation|"
     r"investment\s*(analyst|associate|manager)|portfolio\s*(analyst|associate)", 50),
    (r"\bassociate\b|\banalyst\b", 15),
    (r"innovation", 20),
    (r"controller|controlling|financial\s*analyst", 10),
    # Berufseinsteiger-Signale
    (r"junior|einsteiger|berufseinstieg|absolvent|career\s*starter|entry", 15),
    # Abwertungen
    (r"senior|\bhead\s*of|\bleiter|leitung\b|director|direktor|bereichsleit|abteilungsleit|teamleit|lead\b|principal", -20),
    (r"geschäftsführer\b|geschaeftsfuehrer\b|\bceo\b|\bcfo\b", -30),
    (r"ausbildung|auszubildend|azubi|duales?\s*studium|praktik|werkstudent|working student|internship|intern\b|studierende|masterstudium|berufsbegleitend|abschlussarbeit|bachelorand|masterand|minijob|aushilfe|schüler", -80),
    (r"fahrer|lager|kommission|monteur|mechaniker|elektriker|schlosser|schweiß|pflege|erzieher|verkäufer(in)?\b|kassier|reinigung|koch\b|servicekraft|helfer|produktionsmitarbeiter|maschinenbediener|zerspan|techniker|ingenieur(?!.*vertrieb)|entwickler(?!.*business)|software|developer(?!.*business)|arzt|therapeut|lehrer|call\s*center|telefon", -45),
    (r"außendienst(?!.*(key|international))", -10),
    (r"teilzeit|minijob", -10),
]

# Signale in der Beschreibung (Aufgaben/Profil) – heben auch Stellen mit unscheinbarem Titel
TEXT_GEWICHTE = [
    (r"business development|geschäftsentwicklung|neukundengewinnung im (in- und )?ausland|"
     r"erschließung neuer märkte|markterschließung|new business", 15),
    (r"strategische (projekte|themen|initiativen|unternehmensentwicklung)|unternehmensentwicklung|"
     r"rechte hand der geschäftsführung|direkt an die geschäftsführung|schnittstelle zur geschäftsführung|"
     r"enge zusammenarbeit mit der geschäftsführung", 15),
    (r"due diligence|m&a|mergers|transaktion|private equity|unternehmensbewertung|beteiligungsmanagement|beteiligungsgesellschaft", 10),
    (r"traineeprogramm|trainee-programm|einstiegsprogramm|young professional", 10),
    (r"berufseinsteiger|berufsanfänger|absolvent|erste berufserfahrung", 10),
    (r"betriebswirtschaft|bwl|wirtschaftswissenschaft", 5),
    (r"international", 5),
    (r"strateg", 5),
    (r"geschäftsführung|geschaeftsfuehrung", 5),
    (r"unternehmensberatung|management consulting|strategieberatung|private equity|portfoliounternehmen|"
     r"transaktion|due diligence", 5),
    (r"mehrjährige berufserfahrung|mindestens 5 jahre|langjährige", -10),
]

# Kurzprofil für die KI-Bewertung der Stellenbeschreibungen (keine Namen/Adressen – das Repository ist öffentlich)
KI_PROFIL = """Berufseinsteiger (Abschluss Bachelor Betriebswirtschaft und Management, Hochschule Osnabrück,
Vertiefung Corporate Finance). Vorher abgeschlossene Ausbildung zum Industriekaufmann bei einem mittelständischen
Industrieunternehmen (sieben Abteilungen durchlaufen, u.a. Vertriebsinnendienst und Finanzbuchhaltung, erste
Vertriebserfahrung). Aktuell Praktikant/Bachelorand im Sales Development eines internationalen Maschinenbauers:
strategische Weiterentwicklung des internationalen Händlernetzes, Wettbewerbs-, Markt- und Händleranalysen für den
Director Sales, Bachelorarbeit mit Projektverantwortung für ein neues Bonussystem für Global Sales und After Sales.
Gruppenleiter im Ehrenamt, Mannschaftssport. Reisebereit, auch international.

Gesucht: strategische, zukunftsorientierte Einstiegsrollen mit Entwicklungsperspektive – Business Development,
New Business, strategischer bzw. internationaler Vertrieb, Key Account / Sales Manager, Marktentwicklung,
Händler-/Partnermanagement, außerdem Rollen nah an der Leitung (Referent/Assistenz der Geschäftsführung,
Vorstandsreferent, Unternehmensentwicklung, Inhouse Consulting, Trainee). Ebenfalls gesucht: Einstieg in
die Beratung (Big Four und andere Management-/Strategie-/Unternehmensberatungen, z.B. Consultant, Associate,
Deal Advisory/Transaction Services) sowie Private Equity, M&A, Beteiligungsmanagement und Corporate Finance
(passt zur Vertiefung Corporate Finance). Reine IT-/SAP-Beratung passt nicht.
Die Stelle muss zum akademischen Bildungsweg passen: Tätigkeiten, die man auch mit einer kaufmännischen
Ausbildung ausüben kann (Vertriebsinnendienst, Sachbearbeitung, Auftragsabwicklung, Kundenservice, operativer
Verkauf ohne strategischen Anteil), passen NICHT und bekommen höchstens 30 Punkte. Ebenfalls unpassend:
technische Spezialistenrollen, Stellen mit vielen Jahren geforderter Berufserfahrung, Ausbildung/Praktikum/Werkstudent."""

SCHWELLE_TOP = 60
SCHWELLE_INTERESSANT = 30
