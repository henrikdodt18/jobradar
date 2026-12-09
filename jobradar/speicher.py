"""Merkt sich, welche Stellen schon bekannt sind -> 'NEU'-Markierung bei jedem Lauf."""
import os
import re
import sqlite3
from datetime import date

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jobradar.db")


def _key(j):
    return re.sub(r"\W+", "", (j.get("unternehmen", "") + "|" + j.get("titel", "")).lower())


def markiere_neu(jobs):
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS gesehen (k TEXT PRIMARY KEY, erstmals TEXT)")
    heute = date.today().isoformat()
    for j in jobs:
        k = _key(j)
        row = con.execute("SELECT erstmals FROM gesehen WHERE k=?", (k,)).fetchone()
        if row:
            j["erstmals_gesehen"] = row[0]
            j["neu"] = row[0] == heute
        else:
            con.execute("INSERT INTO gesehen VALUES (?,?)", (k, heute))
            j["erstmals_gesehen"] = heute
            j["neu"] = True
    con.commit()
    con.close()
    return jobs
