"""Baut die Website: holt Messwerte, liest die Beiträge, schreibt HTML nach fertig/."""
import html, json, os, re, shutil, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import markdown, yaml

ORT = Path(__file__).parent
ZIEL = ORT / "fertig"
API = os.environ.get("GEOSPHERE_API", "https://dataset.api.hub.geosphere.at/v1")
WIEN = ZoneInfo("Europe/Vienna")
JETZT = datetime.now(timezone.utc)
TAGE = "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag".split()
MONATE = "Jänner Februar März April Mai Juni Juli August September Oktober November Dezember".split()
K = yaml.safe_load((ORT / "einstellungen.yml").read_text("utf-8"))
esc = lambda s: html.escape(str(s))


def datum(d, tag=True):
    return (f"{TAGE[d.weekday()]}, " if tag else "") + f"{d.day}. {MONATE[d.month - 1]} {d.year}"


def zahl(x, stellen=1):
    s = f"{x:.{stellen}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",").replace("-", "−")


def hole(pfad, **param):
    url = f"{API}/{pfad}?{urllib.parse.urlencode(param, safe=',:')}"
    with urllib.request.urlopen(url, timeout=40) as r:
        d = json.load(r)
    p = d["features"][0]["properties"]["parameters"]
    return d["timestamps"], {k.lower(): v["data"] for k, v in p.items()}


def live():
    """Letzter Messwert und 24-Stunden-Werte. Bei Problemen None, die Seite baut trotzdem."""
    try:
        t, w = hole("station/historical/tawes-v1-10min", parameters="TL,RF,RR,FFX,P",
                    station_ids=K["station_live"],
                    start=f"{JETZT - timedelta(hours=24):%Y-%m-%dT%H:%M}", end=f"{JETZT:%Y-%m-%dT%H:%M}")
        i = max(n for n, v in enumerate(w["tl"]) if v is not None)
        zeit = datetime.fromisoformat(t[i])
        if JETZT - zeit > timedelta(hours=3):
            raise ValueError(f"letzter Messwert zu alt: {zeit}")
        tl = [v for v in w["tl"] if v is not None]
        rr = [v for v in w["rr"] if v is not None and v >= 0]
        voll = lambda x: len(x) >= 130  # mindestens 90 % von 144 Werten
        return dict(zeit=zeit, tl=w["tl"][i], rf=w["rf"][i], ffx=w["ffx"][i], p=w["p"][i],
                    tmin=min(tl) if voll(tl) else None, tmax=max(tl) if voll(tl) else None,
                    rr=sum(rr) if voll(rr) else None)
    except Exception as e:
        print(f"::warning::Livewerte fehlen: {e}")


def frueher(tage):
    """Tageswerte von vor N Jahren für alle gebrauchten Tage, ein Abruf pro Jahr."""
    erg = {}
    for j in sorted({d.year - K["jahre_zurueck"] for d in tage}):
        try:
            t, w = hole("station/historical/klima-v2-1d", parameters="tlmax,tlmin,rr",
                        station_ids=K["station_klima"], start=f"{j}-01-01", end=f"{j}-12-31")
            for n, z in enumerate(t):
                erg[z[:10]] = {k: v[n] for k, v in w.items()}
        except Exception as e:
            print(f"::warning::Klimadaten {j} fehlen: {e}")
    return erg


def lies(pfad):
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?(.*)", pfad.read_text("utf-8-sig").replace("\r\n", "\n"), re.S)
    if not m:
        raise SystemExit(f"{pfad.name}: Der Kopf zwischen den beiden --- fehlt.")
    return yaml.safe_load(m[1]) or {}, m[2]


def beitraege():
    liste = []
    for p in (ORT / "beitraege").glob("*.md"):
        m = re.match(r"(\d{4}-\d\d-\d\d)", p.name)
        if not m:
            raise SystemExit(f"{p.name}: Der Dateiname muss mit dem Datum beginnen, z. B. 2026-12-26.md")
        kopf, text = lies(p)
        if kopf.get("entwurf"):
            continue
        slug = re.sub(r"[^a-z0-9-]", "-", p.stem.lower())
        liste.append(dict(kopf, tag=date.fromisoformat(m[1]), datei=f"{slug}.html",
                          titel=kopf.get("titel") or datum(date.fromisoformat(m[1])),
                          html=markdown.markdown(text)))
    return sorted(liste, key=lambda b: (b["tag"], b["datei"]), reverse=True)


def rahmen(titel, inhalt, kopf=""):
    voll = K["titel"] if titel is None else f"{titel} – {K['titel']}"
    return f"""<!DOCTYPE html>
<html lang="de-AT"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(voll)}</title><meta name="description" content="{esc(K['untertitel'])}">
<link rel="stylesheet" href="stil.css"><link rel="alternate" type="application/atom+xml" href="feed.xml" title="{esc(K['titel'])}">
</head><body>
<header><div class="breit oben"><a class="marke" href="index.html">{esc(K['titel'])}</a>
<nav><a href="archiv.html">Archiv</a><a href="ueber.html">Über</a><a href="https://warnungen.zamg.at">Amtliche Warnungen</a></nav></div>{kopf}</header>
<main class="breit">{inhalt}</main>
<footer><div class="breit"><p>Messwerte: <a href="https://data.hub.geosphere.at">GeoSphere Austria</a>, <a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, bearbeitet</p>
<p><a href="impressum.html">Impressum</a><a href="datenschutz.html">Datenschutz</a><a href="feed.xml">Feed</a></p></div></footer>
</body></html>"""


def landschaft(l, b):
    tal = f"{zahl(l['tl'])} °C" if l else "kein Messwert"
    zeit = (f'<time id="mz" datetime="{l["zeit"].isoformat()}">gemessen um {l["zeit"].astimezone(WIEN):%H:%M} Uhr</time>'
            if l else "Station derzeit nicht erreichbar")
    berg = ""
    if b and b.get("berg_temperatur") is not None:
        berg = (f'<p class="wert berg"><strong>{zahl(float(b["berg_temperatur"]), 0)} °C</strong>'
                f'<span>am Berg, {esc(b.get("berg_hoehe", ""))} m, beim Beitrag vom {b["tag"].day}. {b["tag"].month}.</span></p>')
    return f"""<div class="land"><svg viewBox="0 0 1200 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
<path fill="#a9c3c1" d="M0 150 120 95 230 130 350 60 470 120 560 85 700 140 830 50 960 115 1080 70 1200 125V300H0Z"/>
<path fill="#5f918c" d="M0 205C120 150 210 150 320 195S520 235 620 215 800 130 930 145 1110 200 1200 170V300H0Z"/>
<path fill="#1d5a55" d="M0 250C150 205 260 235 400 262S700 280 820 255 1060 205 1200 235V300H0Z"/></svg>
<div class="breit werte">{berg}<p class="wert tal"><strong>{tal}</strong><span>im Tal, {K['hoehe_tal']} m, {zeit}</span></p></div></div>
<script>(function(){{var t=document.getElementById("mz");if(t&&Date.now()-new Date(t.dateTime)>108e5)t.textContent="Messwert ist älter als drei Stunden"}})()</script>"""


def messwerte(l):
    if not l:
        return ""
    z = []
    if l["tmin"] is not None:
        z.append(("Tiefst- und Höchstwert", f"{zahl(l['tmin'])} / {zahl(l['tmax'])} °C"))
    if l["rr"] is not None:
        z.append(("Niederschlag", f"{zahl(l['rr'])} mm"))
    links = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in z)
    j = []
    if l["rf"] is not None: j.append(("Luftfeuchte", f"{zahl(l['rf'], 0)} %"))
    if l["ffx"] is not None: j.append(("Windspitze", f"{zahl(l['ffx'] * 3.6, 0)} km/h"))
    if l["p"] is not None: j.append(("Luftdruck an der Station", f"{zahl(l['p'], 0)} hPa"))
    jetzt = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in j)
    return (f"<section><h2>Letzte Messung</h2><dl>{jetzt}</dl></section>"
            + (f"<section><h2>Letzte 24 Stunden</h2><dl>{links}</dl></section>" if links else ""))


def damals(tag, werte):
    n = K["jahre_zurueck"]
    try:
        alt = tag.replace(year=tag.year - n)
    except ValueError:  # 29. Februar
        return ""
    w = werte.get(alt.isoformat())
    if not w or w["tlmax"] is None or w["tlmin"] is None:
        return ""
    z = [("Höchstwert", f"{zahl(w['tlmax'])} °C"), ("Tiefstwert", f"{zahl(w['tlmin'])} °C")]
    rr = w["rr"]
    if rr is not None and rr >= 0:
        z.append(("Niederschlag", f"{zahl(rr)} mm"))
    elif rr == -1 and K["minus_eins_ist_trocken"]:
        z.append(("Niederschlag", "keiner"))
    dl = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in z)
    return f'<section class="damals"><h2>Vor {n} Jahren</h2><p>{datum(alt)}</p><dl>{dl}</dl></section>'


def liste(bs):
    return '<ul class="liste">' + "".join(
        f'<li><time datetime="{b["tag"]}">{datum(b["tag"], False)}</time><a href="{b["datei"]}">{esc(b["titel"])}</a></li>' for b in bs) + "</ul>"


def artikel(b, seite, h="h1"):
    return (f'<div class="spalten"><article><p class="datum">{datum(b["tag"])}</p><{h}>{esc(b["titel"])}</{h}>{b["html"]}</article>'
            f"<aside>{seite}</aside></div>")


def feed(bs):
    url = os.environ.get("SEITEN_URL", "").rstrip("/")
    zeit = lambda d: datetime(d.year, d.month, d.day, 6, tzinfo=WIEN).isoformat()
    e = "".join(f'<entry><title>{esc(b["titel"])}</title><id>{url}/{b["datei"]}</id><link href="{url}/{b["datei"]}"/>'
                f'<updated>{zeit(b["tag"])}</updated><content type="html">{esc(b["html"])}</content></entry>' for b in bs[:15])
    return (f'<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>{esc(K["titel"])}</title>'
            f'<id>{url}/</id><link href="{url}/"/><link rel="self" href="{url}/feed.xml"/><author><name>{esc(K["name"])}</name></author>'
            f'<updated>{zeit(bs[0]["tag"]) if bs else JETZT.isoformat()}</updated>{e}</feed>')


def main():
    shutil.rmtree(ZIEL, ignore_errors=True)
    ZIEL.mkdir()
    schreib = lambda n, s: (ZIEL / n).write_text(s, "utf-8")
    bs, l = beitraege(), live()
    heute = JETZT.astimezone(WIEN).date()
    werte = frueher([heute] + [b["tag"] for b in bs])
    neu = bs[0] if bs else None
    seite = messwerte(l) + damals(neu["tag"] if neu else heute, werte)
    if neu:
        inhalt = artikel(neu, seite)
        if bs[1:]:
            inhalt += f"<section class='weitere'><h2>Frühere Beiträge</h2>{liste(bs[1:8])}</section>"
    else:
        inhalt = f"<h1>Bald geht es los</h1>{seite}"
    schreib("index.html", rahmen(None, inhalt, landschaft(l, neu)))
    for b in bs:
        schreib(b["datei"], rahmen(b["titel"], artikel(b, damals(b["tag"], werte))))
    arch = "".join(f"<h2>{MONATE[m - 1]} {j}</h2>" + liste([b for b in bs if (b["tag"].year, b["tag"].month) == (j, m)])
                   for j, m in sorted({(b["tag"].year, b["tag"].month) for b in bs}, reverse=True))
    schreib("archiv.html", rahmen("Archiv", f"<h1>Archiv</h1>{arch}"))
    if not K["email"]:
        print("::warning::In einstellungen.yml fehlt die E-Mail-Adresse für das Impressum.")
    for p in (ORT / "seiten").glob("*.md"):
        kopf, text = lies(p)
        for k in ("name", "wohnort"):
            text = text.replace("{%s}" % k, str(K[k]))
        text = text.replace("{email}", K["email"] or "E-Mail-Adresse fehlt noch")
        schreib(f"{p.stem}.html", rahmen(kopf["titel"], f'<article><h1>{esc(kopf["titel"])}</h1>{markdown.markdown(text)}</article>'))
    schreib("feed.xml", feed(bs))
    shutil.copy(ORT / "stil.css", ZIEL)
    print(f"Fertig: {len(bs)} Beiträge, Livewerte {'ja' if l else 'nein'}, Klimatage {len(werte)}")


if __name__ == "__main__":
    main()
