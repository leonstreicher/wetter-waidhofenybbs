"""Wettersymbole und Kurzübersicht für die nächsten Tage."""
import html
from datetime import timedelta

TAGE = "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag".split()
WOLKE = '<path class="s-wolke" d="M14 35a8 8 0 0 1 .8-16A11 11 0 0 1 36 17.5a8.8 8.8 0 0 1 0 17.5Z"/>'
SONNE = ('<g class="s-sonne"><circle cx="24" cy="24" r="8.5"/><path d="M24 6v5M24 37v5M6 24h5M37 24h5M11.3 11.3l3.5 3.5M33.2 33.2l3.5 3.5'
         'M11.3 36.7l3.5-3.5M33.2 14.8l3.5-3.5"/></g>')
KLEIN = f'<g transform="translate(20 -3) scale(.62)">{SONNE}</g>'
HOCH = lambda s: f'<g transform="translate(0 -6)">{s}</g>'
TROPFEN = '<path class="s-regen" d="M16 34l-2 7M25 34l-2 7M34 34l-2 7"/>'
FLOCKEN = '<g class="s-schnee"><circle cx="15" cy="37" r="2.2"/><circle cx="24" cy="41" r="2.2"/><circle cx="33" cy="37" r="2.2"/></g>'
SYMBOLE = {
    "sonnig": SONNE,
    "heiter": KLEIN + WOLKE,
    "wolkig": WOLKE,
    "nebel": HOCH(WOLKE) + '<path class="s-nebel" d="M9 35h30M13 41h22"/>',
    "regen": HOCH(WOLKE) + TROPFEN,
    "schauer": KLEIN + '<g transform="translate(0 -3)">' + WOLKE + "</g>" + TROPFEN,
    "gewitter": HOCH(WOLKE) + '<path class="s-blitz" d="M26 29l-7 9h5l-2 7 8-10h-5l3-6Z"/>',
    "schnee": HOCH(WOLKE) + FLOCKEN,
    "schneeregen": HOCH(WOLKE) + '<path class="s-regen" d="M16 34l-2 7M34 34l-2 7"/><circle class="s-schnee" cx="24" cy="39" r="2.4"/>',
}


def lies_tag(e):
    """Macht aus "regen, 1, 5" ein Tupel (Symbol, tief, hoch)."""
    teile = [t.strip() for t in str(e).replace("°", "").replace("−", "-").split(",")]
    if len(teile) != 3:
        raise ValueError(f'"{e}" muss so aussehen: regen, 1, 5')
    if teile[0].lower() not in SYMBOLE:
        raise ValueError(f'Symbol "{teile[0]}" gibt es nicht. Möglich sind: {", ".join(SYMBOLE)}')
    tief, hoch = sorted(round(float(t)) for t in teile[1:])
    return teile[0].lower(), tief, hoch


def uebersicht(eintraege, tag):
    """Bis zu drei Tage ab dem Datum des Beitrags. Fehler im Kopf blockieren die Seite nicht."""
    if not eintraege:
        return ""
    if isinstance(eintraege, str):
        eintraege = [eintraege]
    s = ""
    for i, e in enumerate(eintraege[:3]):
        try:
            art, tief, hoch = lies_tag(e)
        except (ValueError, TypeError) as f:
            print(f"::warning::Übersicht vom {tag}: {f}")
            return ""
        d = tag + timedelta(days=i)
        g = lambda t: str(t).replace("-", "−")
        s += (f'<li><strong data-kurz="{d}">{TAGE[d.weekday()]}</strong>'
              f'<svg viewBox="0 0 48 48" role="img" aria-label="{html.escape(art)}">{SYMBOLE[art]}</svg>'
              f'<span class="grad"><span class="weg">Tiefstwert </span>{g(tief)}° <b><span class="weg">Höchstwert </span>{g(hoch)}°</b></span></li>')
    return f'<ul class="kurz">{s}</ul>'
