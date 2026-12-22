"""Ergebnisse als Excel und als HTML-Seite (filterbar, im Browser öffnen)."""
import html
import json
import os
from datetime import datetime

import pandas as pd

SPALTEN = ["neu", "score", "kategorie", "titel", "unternehmen", "ort", "fahrzeit", "quelle",
           "datum", "url", "pruefung", "ki_begruendung", "erstmals_gesehen", "gruende"]
NAMEN = {"neu": "Neu", "score": "Score", "kategorie": "Kategorie", "titel": "Stelle",
         "unternehmen": "Unternehmen", "ort": "Ort", "fahrzeit": "Fahrzeit (min)", "quelle": "Quelle",
         "datum": "Veröffentlicht", "url": "Link", "erstmals_gesehen": "Erstmals gesehen", "ki_begruendung": "KI-Einschätzung", "pruefung": "Prüfung (Studium/Einstieg)",
         "gruende": "Warum dieser Score"}


def tabelle(jobs, min_score=None):
    df = pd.DataFrame(jobs)
    for c in SPALTEN:
        if c not in df.columns:
            df[c] = None
    df = df[SPALTEN]
    if min_score is not None:
        df = df[df["score"] >= min_score]
    return df


def excel(jobs, pfad, links=None):
    df = tabelle(jobs).rename(columns=NAMEN)
    with pd.ExcelWriter(pfad, engine="openpyxl") as w:
        df[df["Score"] >= 30].to_excel(w, sheet_name="Passende Stellen", index=False)
        df.to_excel(w, sheet_name="Alle Stellen", index=False)
        if links:
            pd.DataFrame(links).to_excel(w, sheet_name="Such-Links Portale", index=False)
        for ws in w.book.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                breite = min(70, max(len(str(c.value or "")) for c in col[:200]) + 2)
                ws.column_dimensions[col[0].column_letter].width = breite
    return pfad


def html_bericht(jobs, pfad, statistik, links, ort, minuten, excel_link=None):
    df = tabelle(jobs)
    daten = json.loads(df.to_json(orient="records", force_ascii=False))
    link_html = "".join(
        f"<tr><td>{html.escape(l['begriff'])}</td>" +
        "".join(f'<td><a href="{html.escape(l[p])}" target="_blank">{p}</a></td>'
                for p in ("StepStone", "Indeed", "LinkedIn", "XING")) + "</tr>"
        for l in links or [])
    s = statistik
    neu_suche = os.environ.get("JOBRADAR_NEUE_SUCHE", "")
    extra = ""
    if excel_link:
        extra += f' · <a href="{excel_link}">Excel herunterladen</a>'
    if neu_suche:
        extra += f' · <a href="{html.escape(neu_suche)}" target="_blank">Neue Suche mit anderem Ort/Radius starten</a>'
    inhalt = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JobRadar – {html.escape(ort)} ({minuten} min)</title>
<style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:24px;color:#1d2430;background:#f6f7f9}}
h1{{margin:0 0 4px}} .sub{{color:#5b6472;margin-bottom:16px}}
.kpis{{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}}
.kpi{{background:#fff;border:1px solid #e2e5ea;border-radius:8px;padding:10px 14px;min-width:120px}}
.kpi b{{display:block;font-size:22px}}
.ctl{{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:12px 0}}
input,select{{padding:6px 8px;border:1px solid #c9ced6;border-radius:6px}}
table{{border-collapse:collapse;width:100%;background:#fff}} .wrap{{overflow-x:auto}}
th,td{{border-bottom:1px solid #eceff3;padding:6px 8px;text-align:left;font-size:14px;vertical-align:top}}
th{{background:#eef1f5;cursor:pointer;position:sticky;top:0}}
.Top-Match{{background:#e7f6ec}} .Interessant{{background:#fffbe6}}
\n.ki{{color:#5b6472;font-size:12.5px;margin-top:2px}}\n.neu{{background:#1f6feb;color:#fff;border-radius:4px;padding:1px 5px;font-size:11px}}
details{{margin:18px 0}}
</style></head><body>
<h1>JobRadar</h1>
<div class="sub">Umkreis {minuten} min Fahrzeit um {html.escape(ort)} · Stand {datetime.now():%d.%m.%Y %H:%M}{extra}</div>
<div class="kpis">
<div class="kpi"><b>{s.get('top',0)}</b>Top-Matches</div>
<div class="kpi"><b>{s.get('interessant',0)}</b>Interessant</div>
<div class="kpi"><b>{s.get('ungeprueft',0)}</b>passender Titel, Text nicht lesbar</div>
<div class="kpi"><b>{s.get('aussortiert',0)}</b>aussortiert (kein Studium, Erfahrung Pflicht, Versicherung, Vermittler)</div>
<div class="kpi"><b>{s.get('stellen',0)}</b>Stellen gesamt</div>
<div class="kpi"><b>{s.get('firmen',0)}</b>Websites durchsucht</div>
<div class="kpi"><b>{s.get('mit_karriereseite',0)}</b>mit Karriereseite</div>
<div class="kpi"><b>{s.get('browser_seiten',0)}</b>Karriereseiten im Browser geöffnet (+{s.get('browser_neu',0)} Stellen)</div>
<div class="kpi"><b>{s.get('ki_bewertet',0)}</b>von KI gelesen</div>
</div>
<div class="ctl">
<input id="q" placeholder="Filter: Titel, Firma, Ort …" size="34">
<select id="kat"><option value="">Alle Kategorien</option><option selected>Top-Match + Interessant</option>
<option>Top-Match</option><option>Interessant</option><option>Nicht prüfbar</option><option>Aussortiert</option><option>Vielleicht</option><option>Unpassend</option></select>
<label><input type="checkbox" id="nurneu"> nur neue</label>
<label><input type="checkbox" id="nurtrainee"> nur Trainee</label>
<span id="anz"></span></div>
<div class="wrap"><table id="t"><thead><tr><th data-k="score">Score</th><th data-k="titel">Stelle</th>
<th data-k="unternehmen">Unternehmen</th><th data-k="ort">Ort</th><th data-k="fahrzeit">Fahrzeit</th>
<th data-k="quelle">Quelle</th><th data-k="datum">Datum</th></tr></thead><tbody></tbody></table></div>
<details><summary><b>Such-Links für StepStone, Indeed, LinkedIn, XING</b> (dürfen nicht automatisch ausgelesen werden – 1 Klick)</summary>
<table><tr><th>Begriff</th><th colspan="4">Portal</th></tr>{link_html}</table></details>
<script>
const D={json.dumps(daten, ensure_ascii=False).replace("</", "<\\/")};
let sk="score",sd=-1;
function esc(s){{return (s??"").toString().replace(/[&<>"]/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]))}}
function r(){{
 const q=document.getElementById('q').value.toLowerCase(),k=document.getElementById('kat').value,n=document.getElementById('nurneu').checked,tr=document.getElementById('nurtrainee').checked;
 let rows=D.filter(j=>(!q||[j.titel,j.unternehmen,j.ort].join(' ').toLowerCase().includes(q))
  &&(!k||(k==='Top-Match + Interessant'?['Top-Match','Interessant'].includes(j.kategorie):j.kategorie===k))&&(!n||j.neu)&&(!tr||/trainee|graduate|einstiegsprogramm|direkteinstieg/i.test(j.titel||'')));
 rows.sort((a,b)=>{{const x=a[sk]??'',y=b[sk]??'';return (x>y?1:x<y?-1:0)*sd}});
 document.getElementById('anz').textContent=rows.length+' Stellen';
 document.querySelector('#t tbody').innerHTML=rows.map(j=>`<tr class="${{j.kategorie}}"><td title="${{esc(j.gruende)}}">${{j.score}}</td>
 <td>${{j.neu?'<span class="neu">NEU</span> ':''}}<a href="${{esc(j.url)}}" target="_blank">${{esc(j.titel)}}</a>${{j.pruefung?'<div class="ki">'+esc(j.pruefung)+'</div>':''}}${{j.ki_begruendung?'<div class="ki">'+esc(j.ki_begruendung)+'</div>':''}}</td>
 <td>${{esc(j.unternehmen)}}</td><td>${{esc(j.ort)}}</td><td>${{j.fahrzeit==null?'':Math.round(j.fahrzeit)+' min'}}</td>
 <td>${{esc(j.quelle)}}</td><td>${{esc(j.datum)}}</td></tr>`).join('');
}}
document.querySelectorAll('th[data-k]').forEach(th=>th.onclick=()=>{{const k=th.dataset.k;sd=(sk===k)?-sd:(k==='score'?-1:1);sk=k;r()}});
['q','kat','nurneu','nurtrainee'].forEach(id=>document.getElementById(id).addEventListener('input',r));
r();
</script></body></html>"""
    with open(pfad, "w", encoding="utf-8") as f:
        f.write(inhalt)
    return pfad


def speichere_alles(jobs, statistik, links, ort, minuten, ordner="ergebnisse", webseite=False):
    os.makedirs(ordner, exist_ok=True)
    if webseite:  # feste Namen für die Online-Seite
        x = excel(jobs, os.path.join(ordner, "JobRadar.xlsx"), links)
        h = html_bericht(jobs, os.path.join(ordner, "index.html"), statistik, links, ort, minuten,
                         excel_link="JobRadar.xlsx")
        return x, h
    stempel = datetime.now().strftime("%Y-%m-%d_%H%M")
    x = excel(jobs, os.path.join(ordner, f"JobRadar_{stempel}.xlsx"), links)
    h = html_bericht(jobs, os.path.join(ordner, f"JobRadar_{stempel}.html"), statistik, links, ort, minuten)
    return x, h
