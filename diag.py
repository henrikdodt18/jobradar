import json, base64, sys
from jobradar import crawler, net, jobboersen
from jobradar.crawler import crawl_firma
orig_get = net.get
besucht = []
def spy(url, *a, **k):
    besucht.append(url); return orig_get(url, *a, **k)
net.get = spy
for name, web in [("Heytex", "https://www.heytex.com"), ("Piepenbrock", "https://www.piepenbrock.de"),
                  ("Bischof+Klein", "https://www.bk-international.com")]:
    besucht.clear()
    jobs, n, k = crawl_firma({"name": name, "website": web, "domain": web.split("//")[1].removeprefix("www.")})
    print(f"\n=== {name}: {len(jobs)} Stellen, Seiten {n}, Karriere {k}")
    for u in besucht: print("   besucht:", u)
    for j in jobs[:40]: print("   -", j["titel"][:90], "|", j["url"][:100])
print("\n=== Arbeitsagentur")
for q in ["New Business Development Manager", "Referent des geschäftsführenden Gesellschafters", "Sales Representative Consumer Products", "Heytex", "Piepenbrock", "Bischof"]:
    r = net.get(jobboersen.BA_ENDPUNKTE[0], headers=jobboersen.BA_HEADER, params={"was": q, "wo": "Ostercappeln", "umkreis": 70, "size": 10})
    d = r.json(); print(f"-- '{q}': {d.get('maxErgebnisse')}")
    for s in d.get("ergebnisliste", [])[:6]: print("   ", s.get("stellenangebotsTitel","")[:80], "|", s.get("firma"), "|", s.get("referenznummer"))
r = net.get(jobboersen.BA_ENDPUNKTE[0], headers=jobboersen.BA_HEADER, params={"was": "Business Development", "wo": "Osnabrück", "umkreis": 50, "size": 1})
s = r.json()["ergebnisliste"][0]; print("\nFELDER:", sorted(s.keys())); ref = s["referenznummer"]
for u in [f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobdetails/{ref}",
          f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/{base64.b64encode(ref.encode()).decode()}",
          f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobdetails/{base64.b64encode(ref.encode()).decode()}",
          f"https://rest.arbeitsagentur.de/jobboerse/jobdetail-service/pc/v1/jobdetails/{ref}",
          f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}"]:
    try:
        r = net.get(u, headers=jobboersen.BA_HEADER); t = r.content.decode("utf-8", "replace")
        print("\nDETAIL", r.status_code, u, len(t)); print(t[:1500])
    except Exception as e: print("DETAIL ERR", u, e)
