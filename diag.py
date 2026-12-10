import re, json
from bs4 import BeautifulSoup
from jobradar import net
for u in ["https://berufseinsteiger-bk-international.career.softgarden.de/de/",
          "https://profis-bk-international.career.softgarden.de/de/",
          "https://jobs.freudenberg.com/freudenberg/?company=FPM",
          "https://www.mehlerheytex.com/en/about-us/career",
          "https://jobs.piepenbrock.de/jobsuche/"]:
    try:
        r = net.get(u); t = r.content.decode("utf-8", "replace")
    except Exception as e:
        print("ERR", u, e); continue
    s = BeautifulSoup(t, "lxml")
    print(f"\n##### {u} -> {r.status_code} {r.url} len={len(t)}")
    print("TITLE", s.title.string if s.title else "")
    links = [(a.get_text(" ", strip=True)[:70], a["href"][:140]) for a in s.find_all("a", href=True)]
    for x in links:
        if re.search(r"job|stelle|career|karriere|position|vacanc", x[1], re.I): print("  A", x)
    for m in sorted(set(re.findall(r"https?://[^\"' <>]*(?:api|json|feed|rss|xml|jobs?)[^\"' <>]*", t)))[:25]: print("  URL", m[:160])
    for sc in s.find_all("script", src=True)[:15]: print("  SCRIPT", sc["src"][:150])
    i = t.find("m/w/d"); print("  m/w/d-Kontext:", t[max(0,i-300):i+100].replace("\n"," ") if i>=0 else "keins")
    i = t.lower().find("business development"); print("  BD-Kontext:", t[max(0,i-300):i+200].replace("\n"," ") if i>=0 else "keins")
for u in ["https://berufseinsteiger-bk-international.career.softgarden.de/de/?format=json",
          "https://bk-international.softgarden.io/de/widgets/jobs",
          "https://jobs.freudenberg.com/freudenberg/search/?q=heytex",
          "https://jobs.freudenberg.com/search/?q=Business+Development&locationsearch=Bramsche",
          "https://www.heytex.com/de/karriere", "https://www.heytex.com/karriere"]:
    try:
        r = net.get(u); t = r.content.decode("utf-8","replace"); print(f"\n##### {u} -> {r.status_code} {r.url} len={len(t)}")
        for m in re.findall(r"[^<>]{0,80}(?:m/w/d|w/m/d|Business Development)[^<>]{0,80}", t)[:15]: print("   T", m.strip()[:160])
        for a in BeautifulSoup(t,"lxml").find_all("a", href=True):
            if re.search(r"job", a["href"], re.I) and len(a.get_text(strip=True))>8: print("   A", a.get_text(" ",strip=True)[:70], "|", a["href"][:130])
    except Exception as e: print("ERR", u, e)
