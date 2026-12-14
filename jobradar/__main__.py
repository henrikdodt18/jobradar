"""Kommandozeile.

Lokal, alles in einem:
    python -m jobradar --ort Ostercappeln --minuten 40

Auf dem Server (verteilt):
    python -m jobradar vorbereiten --ort Ostercappeln --minuten 40 --ordner arbeit
    python -m jobradar crawlen --teil 3 --teile 10 --ordner arbeit
    python -m jobradar abschluss --ordner arbeit --webseite seite
"""
import argparse
import glob
import os
import sys
import time
import webbrowser

from . import bericht, pipeline, profil


def _gemeinsam(ap):
    ap.add_argument("--ort", default="Ostercappeln")
    ap.add_argument("--minuten", type=int, default=40, help="max. Fahrzeit mit dem Auto")
    ap.add_argument("--begriffe", help="eigene Suchbegriffe, durch Komma getrennt")
    ap.add_argument("--eigene-liste", default="firmen_eigene.txt")
    ap.add_argument("--nur-eigene", action="store_true", help="nur eigene Liste + Startliste crawlen")
    ap.add_argument("--ohne-websites", action="store_true")
    ap.add_argument("--ohne-arbeitsagentur", action="store_true")
    ap.add_argument("--mit-laeden", action="store_true", help="auch Läden/Einzelhandel aus OSM")
    ap.add_argument("--max-firmen", type=int, help="z.B. 50 für einen schnellen Testlauf")


def _begriffe(a):
    return [b.strip() for b in a.begriffe.split(",") if b.strip()] if a.begriffe else profil.SUCHBEGRIFFE


def _ausgabe(jobs, stat, links, ort, minuten, webseite):
    if webseite:
        x, h = bericht.speichere_alles(jobs, stat, links, ort, minuten, ordner=webseite, webseite=True)
    else:
        x, h = bericht.speichere_alles(jobs, stat, links, ort, minuten)
    print(f"\nExcel: {os.path.abspath(x)}\nHTML:  {os.path.abspath(h)}")
    for j in [j for j in jobs if j["score"] >= 30][:30]:
        fz = f"{j['fahrzeit']:.0f} min" if j.get("fahrzeit") else "?"
        print(f"{j['score']:>4}  {j['titel'][:60]:<60}  {(j.get('unternehmen') or '')[:28]:<28} {fz}")
    return h


def cmd_vorbereiten(argv):
    ap = argparse.ArgumentParser(prog="jobradar vorbereiten")
    _gemeinsam(ap)
    ap.add_argument("--ordner", default="arbeit")
    a = ap.parse_args(argv)
    begriffe = _begriffe(a)
    start, ba, liste = pipeline.vorbereiten(
        a.ort, a.minuten, begriffe, not a.ohne_arbeitsagentur, not a.ohne_websites, a.mit_laeden,
        a.eigene_liste, a.nur_eigene, a.max_firmen)
    pipeline.speichere_json({"ort": a.ort, "minuten": a.minuten, "start": start, "begriffe": begriffe,
                             "eigene_begriffe": bool(a.begriffe), "t0": time.time()},
                            os.path.join(a.ordner, "meta.json"))
    pipeline.speichere_json(ba, os.path.join(a.ordner, "ba.json"))
    pipeline.speichere_json(liste, os.path.join(a.ordner, "firmen.json"))
    print(f"Vorbereitet: {len(ba)} Stellen Arbeitsagentur, {len(liste)} Firmenwebsites")


def cmd_crawlen(argv):
    ap = argparse.ArgumentParser(prog="jobradar crawlen")
    ap.add_argument("--teil", type=int, required=True, help="0-basiert")
    ap.add_argument("--teile", type=int, required=True)
    ap.add_argument("--ordner", default="arbeit")
    ap.add_argument("--threads", type=int, default=48)
    ap.add_argument("--max-minuten", type=float, default=30)
    ap.add_argument("--browser-minuten", type=float, default=30, help="0 = ohne Browser-Durchgang")
    ap.add_argument("--browser-parallel", type=int, default=6)
    a = ap.parse_args(argv)
    liste = pipeline.lade_json(os.path.join(a.ordner, "firmen.json"))
    teil = liste[a.teil::a.teile]  # reihum verteilt -> gleichmäßige Mischung
    jobs, stat = pipeline.crawle_liste(teil, a.threads, max_minuten=a.max_minuten)
    if a.browser_minuten > 0:
        jobs = pipeline.browser_durchgang(teil, jobs, stat, a.browser_minuten, a.browser_parallel)
    pipeline.speichere_json({"jobs": jobs, "stat": stat}, os.path.join(a.ordner, f"teil_{a.teil:02d}.json"))
    print(f"Teil {a.teil + 1}/{a.teile}: {len(teil)} Websites, {len(jobs)} Stellen", flush=True)
    os._exit(0)  # hängende Threads nicht abwarten


def cmd_abschluss(argv):
    ap = argparse.ArgumentParser(prog="jobradar abschluss")
    ap.add_argument("--ordner", default="arbeit")
    ap.add_argument("--webseite", default="seite")
    a = ap.parse_args(argv)
    meta = pipeline.lade_json(os.path.join(a.ordner, "meta.json"))
    jobs = pipeline.lade_json(os.path.join(a.ordner, "ba.json"))
    stat = {"firmen": 0, "mit_karriereseite": 0, "seiten": 0, "browser_seiten": 0, "browser_neu": 0}
    teile = sorted(glob.glob(os.path.join(a.ordner, "**", "teil_*.json"), recursive=True))
    for p in teile:
        d = pipeline.lade_json(p)
        jobs += d["jobs"]
        for k in stat:
            stat[k] += d["stat"].get(k, 0)
    print(f"{len(teile)} Teilergebnisse zusammengeführt")
    begriffe = meta["begriffe"]
    jobs, stat, links = pipeline.abschliessen(jobs, stat, begriffe, meta["ort"], meta["minuten"],
                                              begriffe if meta.get("eigene_begriffe") else None,
                                              start=meta.get("start"))
    stat["dauer_min"] = round((time.time() - meta["t0"]) / 60, 1)
    _ausgabe(jobs, stat, links, meta["ort"], meta["minuten"], a.webseite)


def cmd_alles(argv):
    ap = argparse.ArgumentParser(description="JobRadar – Stellen im Umkreis finden")
    _gemeinsam(ap)
    ap.add_argument("--threads", type=int, default=24)
    ap.add_argument("--webseite", help="Ordner für die Online-Ergebnisseite (index.html + JobRadar.xlsx)")
    a = ap.parse_args(argv)
    begriffe = _begriffe(a)
    jobs, stat, links = pipeline.lauf(
        ort=a.ort, minuten=a.minuten, begriffe=begriffe,
        extra_begriffe=begriffe if a.begriffe else None,
        mit_ba=not a.ohne_arbeitsagentur, mit_websites=not a.ohne_websites,
        mit_laeden=a.mit_laeden, eigene_liste=a.eigene_liste, nur_eigene=a.nur_eigene,
        max_firmen=a.max_firmen, threads=a.threads)
    h = _ausgabe(jobs, stat, links, a.ort, a.minuten, a.webseite)
    if not a.webseite:
        try:
            webbrowser.open("file://" + os.path.abspath(h))
        except Exception:
            pass


def main():
    befehle = {"vorbereiten": cmd_vorbereiten, "crawlen": cmd_crawlen, "abschluss": cmd_abschluss}
    if len(sys.argv) > 1 and sys.argv[1] in befehle:
        befehle[sys.argv[1]](sys.argv[2:])
    else:
        cmd_alles(sys.argv[1:])


if __name__ == "__main__":
    main()
