import re
from . import profil

_TITEL = [(re.compile(p, re.I), w) for p, w in profil.TITEL_GEWICHTE]
_TEXT = [(re.compile(p, re.I), w) for p, w in profil.TEXT_GEWICHTE]


def bewerte(titel: str, text: str = "", extra_begriffe=None):
    """Gibt (score, kategorie, gründe) zurück."""
    t = (titel or "").lower()
    score, gruende = 0, []
    for rx, w in _TITEL:
        if rx.search(t):
            score += w
            gruende.append(f"{'+' if w > 0 else ''}{w} {rx.pattern[:30]}")
    if text:
        x = text.lower()
        for rx, w in _TEXT:
            if rx.search(x):
                score += w
    for b in extra_begriffe or []:
        b = b.strip().lower()
        if b and b in t:
            score += 20
            gruende.append(f"+20 Suchbegriff '{b}'")
    if score >= profil.SCHWELLE_TOP:
        kat = "Top-Match"
    elif score >= profil.SCHWELLE_INTERESSANT:
        kat = "Interessant"
    elif score > 0:
        kat = "Vielleicht"
    else:
        kat = "Unpassend"
    return score, kat, "; ".join(gruende)
