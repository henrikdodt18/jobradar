import json, base64
from jobradar import net, geo, jobboersen
r = net.get("https://berufseinsteiger-bk-international.career.softgarden.de/jobs.feed.json")
print("FEED", r.status_code, r.headers.get("content-type"))
d = r.json(); print("TYP", type(d).__name__, (list(d.keys()) if isinstance(d, dict) else len(d)))
items = d if isinstance(d, list) else (d.get("items") or d.get("jobs") or d.get("data") or [])
print("ANZAHL", len(items)); 
if items: print(json.dumps(items[0], ensure_ascii=False, indent=1)[:2500])
for it in items[:40]:
    print(" -", (it.get("title") or it.get("name") or "")[:90], "|", it.get("url") or it.get("link") or it.get("id"))
start = (52.3520, 8.2270)
print("FAHRZEIT Lengerich Rahestr.", geo.fahrzeiten(start, [(52.1849, 7.8601), (52.1750, 7.8667)]))
for ref in ["16274-0068647223-S", "13103-3148223_4091945-S"]:
    u = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/" + base64.b64encode(ref.encode()).decode()
    r = net.get(u, headers=jobboersen.BA_HEADER); j = r.json()
    print("\nDETAIL", ref, r.status_code, sorted(j.keys()))
    print((j.get("stellenangebotsBeschreibung") or "")[:3000])
