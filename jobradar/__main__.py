"""Kommandozeile:  python -m jobradar --ort Ostercappeln --minuten 50"""
import argparse
import os
import webbrowser

from . import bericht, pipeline, profil


def main():
    ap = argparse.ArgumentParser(description="JobRadar – Stellen im Umkreis finden")
    ap.add_argument("--ort", default="Ostercappeln")
    ap.add_argument("--minuten", type=int, default=50, help="max. Fahrzeit mit dem Auto")
    ap.add_argument("--begriffe", help="eigene Suchbegriffe, durch Komma getrennt")
    ap.add_argument("--eigene-liste", default="firmen_eigene.txt")
    ap.add_argument("--nur-eigene", action="store_true", help="nur eigene Liste + Startliste crawlen")
    ap.add_argument("--ohne-websites", action="store_true")
    ap.add_argument("--ohne-arbeitsagentur", action="store_true")
    ap.add_argument("--mit-laeden", action="store_true", help="auch Läden/Einzelhandel aus OSM")
    ap.add_argument("--max-firmen", type=int, help="z.B. 50 für einen schnellen Testlauf")
    ap.add_argument("--threads", type=int, default=24)
    ap.add_argument("--webseite", help="Ordner für die Online-Ergebnisseite (index.html + JobRadar.xlsx)")
    a = ap.parse_args()

    begriffe = [b.strip() for b in a.begriffe.split(",")] if a.begriffe else profil.SUCHBEGRIFFE
    jobs, stat, links = pipeline.lauf(
        ort=a.ort, minuten=a.minuten, begriffe=begriffe,
        extra_begriffe=begriffe if a.begriffe else None,
        mit_ba=not a.ohne_arbeitsagentur, mit_websites=not a.ohne_websites,
        mit_laeden=a.mit_laeden, eigene_liste=a.eigene_liste, nur_eigene=a.nur_eigene,
        max_firmen=a.max_firmen, threads=a.threads)
    if a.webseite:
        x, h = bericht.speichere_alles(jobs, stat, links, a.ort, a.minuten, ordner=a.webseite, webseite=True)
    else:
        x, h = bericht.speichere_alles(jobs, stat, links, a.ort, a.minuten)
    print(f"\nExcel: {os.path.abspath(x)}\nHTML:  {os.path.abspath(h)}")
    for j in [j for j in jobs if j["score"] >= 30][:25]:
        fz = f"{j['fahrzeit']:.0f} min" if j.get("fahrzeit") else "?"
        print(f"{j['score']:>4}  {j['titel'][:60]:<60}  {j['unternehmen'][:28]:<28} {fz}")
    if a.webseite:
        return
    try:
        webbrowser.open("file://" + os.path.abspath(h))
    except Exception:
        pass


if __name__ == "__main__":
    main()
