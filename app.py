"""JobRadar – Oberfläche im Browser.  Start:  streamlit run app.py"""
import os

import pandas as pd
import streamlit as st

from jobradar import bericht, pipeline, profil

st.set_page_config(page_title="JobRadar", page_icon="🎯", layout="wide")
st.title("🎯 JobRadar")
st.caption("Durchsucht die Jobbörse der Arbeitsagentur und alle Firmenwebsites im Umkreis "
           "nach Stellen in Business Development, strategischem Vertrieb und Referentenrollen.")

with st.sidebar:
    st.header("Suche")
    ort = st.text_input("Ort", "Ostercappeln")
    minuten = st.slider("Max. Fahrzeit (Minuten, Auto)", 10, 90, 50, 5)
    begriffe_txt = st.text_area("Suchbegriffe (eine Zeile je Begriff)",
                                "\n".join(profil.SUCHBEGRIFFE), height=260)
    st.header("Quellen")
    mit_ba = st.checkbox("Jobbörse der Arbeitsagentur", True)
    mit_web = st.checkbox("Firmenwebsites im Umkreis", True)
    nur_eigene = st.checkbox("…nur Startliste + eigene Firmenliste (schnell)", False)
    mit_laeden = st.checkbox("Auch Läden/Einzelhandel einbeziehen", False)
    max_firmen = st.number_input("Max. Websites (0 = alle)", 0, 50000, 0, 50,
                                 help="Für einen schnellen Test z.B. 100")
    threads = st.slider("Parallele Abrufe", 4, 48, 24)
    eigene = st.text_area("Eigene Firmen ergänzen (Name; Website – je Zeile)",
                          open("firmen_eigene.txt", encoding="utf-8").read()
                          if os.path.exists("firmen_eigene.txt") else "", height=120)
    los = st.button("🔎 Suche starten", type="primary", use_container_width=True)

if los:
    with open("firmen_eigene.txt", "w", encoding="utf-8") as f:
        f.write(eigene)
    begriffe = [b.strip() for b in begriffe_txt.splitlines() if b.strip()]
    logbox = st.empty()
    bar = st.progress(0.0, text="Starte …")
    zeilen = []

    def log(msg):
        zeilen.append(msg)
        logbox.code("\n".join(zeilen[-14:]))

    def fortschritt(i, n, dom):
        bar.progress(i / n, text=f"Website {i}/{n}: {dom}")

    try:
        jobs, stat, links = pipeline.lauf(
            ort=ort, minuten=minuten, begriffe=begriffe,
            extra_begriffe=[b for b in begriffe if b not in profil.SUCHBEGRIFFE],
            mit_ba=mit_ba, mit_websites=mit_web, mit_laeden=mit_laeden,
            eigene_liste="firmen_eigene.txt", nur_eigene=nur_eigene,
            max_firmen=max_firmen or None, threads=threads, log=log, fortschritt=fortschritt)
    except Exception as e:
        st.error(f"Fehler: {e}")
        st.stop()
    bar.progress(1.0, text="Fertig")
    x, h = bericht.speichere_alles(jobs, stat, links, ort, minuten)
    st.session_state.update(jobs=jobs, stat=stat, links=links, x=x, h=h)

if "jobs" in st.session_state:
    jobs, stat = st.session_state["jobs"], st.session_state["stat"]
    c = st.columns(5)
    c[0].metric("Top-Matches", stat.get("top", 0))
    c[1].metric("Interessant", stat.get("interessant", 0))
    c[2].metric("Stellen gesamt", stat.get("stellen", 0))
    c[3].metric("Websites durchsucht", stat.get("firmen", 0))
    c[4].metric("Dauer (min)", stat.get("dauer_min", 0))

    df = bericht.tabelle(jobs)
    f1, f2, f3 = st.columns([2, 2, 1])
    kat = f1.multiselect("Kategorie", ["Top-Match", "Interessant", "Vielleicht", "Unpassend"],
                         ["Top-Match", "Interessant"])
    q = f2.text_input("Filter (Titel, Firma, Ort)")
    nur_neu = f3.checkbox("nur neue")
    v = df[df["kategorie"].isin(kat)]
    if q:
        m = v[["titel", "unternehmen", "ort"]].astype(str).apply(lambda s: s.str.contains(q, case=False))
        v = v[m.any(axis=1)]
    if nur_neu:
        v = v[v["neu"] == True]  # noqa: E712
    st.dataframe(v.rename(columns=bericht.NAMEN), use_container_width=True, height=600, hide_index=True,
                 column_config={"Link": st.column_config.LinkColumn("Link", display_text="öffnen")})

    d1, d2 = st.columns(2)
    with open(st.session_state["x"], "rb") as f:
        d1.download_button("⬇️ Excel herunterladen", f, file_name=os.path.basename(st.session_state["x"]))
    with open(st.session_state["h"], "rb") as f:
        d2.download_button("⬇️ HTML-Bericht herunterladen", f, file_name=os.path.basename(st.session_state["h"]))

    with st.expander("Such-Links für StepStone, Indeed, LinkedIn, XING (1 Klick je Portal)"):
        st.caption("Diese Portale verbieten automatisches Auslesen – die Links öffnen die fertige Suche.")
        st.dataframe(pd.DataFrame(st.session_state["links"]), hide_index=True, use_container_width=True,
                     column_config={p: st.column_config.LinkColumn(p, display_text=p)
                                    for p in ("StepStone", "Indeed", "LinkedIn", "XING")})
else:
    st.info("Links Ort und Fahrzeit einstellen und **Suche starten** klicken. "
            "Ein kompletter Lauf über alle Firmenwebsites dauert je nach Region 20–60 Minuten.")
