"""Baut die Website: holt Messwerte, liest die Beiträge, schreibt HTML nach fertig/."""
import hashlib, html, json, os, re, shutil, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import markdown, yaml
import symbole

ORT = Path(__file__).parent
ZIEL = ORT / "fertig"
API = os.environ.get("GEOSPHERE_API", "https://dataset.api.hub.geosphere.at/v1")
WARN_API = os.environ.get("WARN_API", "https://warnungen.zamg.at/wsapp/api")
WARN_SEITE = "https://warnungen.zamg.at"
WARN_ORT = dict(lat=47.96, lon=14.774, lang="de")  # Stadtgebiet Waidhofen an der Ybbs
WARN_ART = {1: "Wind", 2: "Regen", 3: "Schnee", 4: "Glatteis", 5: "Gewitter", 6: "Hitze", 7: "Kälte"}
WARN_STUFE = {1: "Gelb", 2: "Orange", 3: "Rot"}
KLIMALINK = '<a href="klima.html">Klima</a>' if (ORT / "klimaseite.py").exists() else ""
BASIS = os.environ.get("SEITEN_URL", "").rstrip("/")
WIEN = ZoneInfo("Europe/Vienna")
JETZT = datetime.now(timezone.utc)
TAGE = "Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag".split()
MONATE = "Jänner Februar März April Mai Juni Juli August September Oktober November Dezember".split()
K = yaml.safe_load((ORT / "einstellungen.yml").read_text("utf-8"))
FOTOARTEN = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
WEBCAM = "https://webcam.waidhofen.at/stadtturm/current.jpg"  # Webcam der Stadt, Blick vom Schlossturm
WEBCAM_SEITE = "https://www.waidhofen.at/webcam"
esc = lambda s: html.escape(str(s))
# Besucherzähler GoatCounter: Kurzname aus einstellungen.yml, die ganze Adresse geht auch
ZAEHLER = re.sub(r"^https?://|\.goatcounter\.com.*$", "", str(K.get("zaehler") or "").strip().lower())
if ZAEHLER and not re.fullmatch(r"[a-z0-9-]+", ZAEHLER):
    print("::warning::Der Eintrag bei zaehler in einstellungen.yml ist kein gültiger GoatCounter-Name, es wird nicht gezählt.")
    ZAEHLER = ""
ZAEHLSKRIPT = (f'<script data-goatcounter="https://{ZAEHLER}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
               if ZAEHLER else "")

# Als App am Startbildschirm: Name unter dem Symbol. Dort gibt es keinen Knopf zum Neuladen,
# deshalb lädt sich die Seite selbst neu, wenn man sie nach mehr als 30 Minuten wieder öffnet.
APPNAME = str(K.get("app_name") or "Wetter WY")
APPSKRIPT = ('<script>(function(){if(!(navigator.standalone||matchMedia("(display-mode: standalone)").matches))return;'
             'var t=Date.now();document.addEventListener("visibilitychange",function(){'
             'if(!document.hidden&&navigator.onLine&&Date.now()-t>18e5)location.reload()})})()</script>')


def app():
    """Beschreibung für den Startbildschirm. Die Pfade gelten auch nach einem Wechsel der Domain."""
    bilder = [{"src": n, "sizes": f"{g}x{g}", "type": "image/png", "purpose": z}
              for n, g in (("symbol.png", 192), ("symbol-gross.png", 512)) if (ORT / n).exists() for z in ("any", "maskable")]
    return json.dumps({"name": K["titel"], "short_name": APPNAME, "description": K["untertitel"], "lang": "de-AT",
                       "start_url": "./", "scope": "./", "display": "standalone",
                       "background_color": "#eef3f2", "theme_color": "#d6e4e4", "icons": bilder}, ensure_ascii=False, indent=1)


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
        t, w = hole("station/historical/tawes-v1-10min", parameters="TL,RF,RR,FFX,PRED",
                    station_ids=K.get("station_live", "11071"),
                    start=f"{JETZT - timedelta(hours=24):%Y-%m-%dT%H:%M}", end=f"{JETZT:%Y-%m-%dT%H:%M}")
        i = max(n for n, v in enumerate(w["tl"]) if v is not None)
        zeit = datetime.fromisoformat(t[i])
        if JETZT - zeit > timedelta(hours=3):
            raise ValueError(f"letzter Messwert zu alt: {zeit}")
        tl = [v for v in w["tl"] if v is not None]
        rr = [v for v in w["rr"] if v is not None and v >= 0]
        voll = lambda x: len(x) >= 130  # mindestens 90 % von 144 Werten
        return dict(zeit=zeit, tl=w["tl"][i], rf=w["rf"][i], ffx=w["ffx"][i], p=w["pred"][i],
                    tmin=min(tl) if voll(tl) else None, tmax=max(tl) if voll(tl) else None,
                    rr=sum(rr) if voll(rr) else None)
    except Exception as e:
        print(f"::warning::Livewerte fehlen: {e}")


def warnungen():
    """Amtliche Warnungen der GeoSphere Austria. Klappt der Abruf nicht, sagt die Seite das auch."""
    try:
        with urllib.request.urlopen(f"{WARN_API}/getWarningsForCoords?{urllib.parse.urlencode(WARN_ORT)}", timeout=30) as r:
            d = json.load(r)
        liste = []
        for w in d["properties"]["warnings"]:
            p = w["properties"]
            info = p.get("rawinfo") or {}
            zeit = lambda roh, text: (datetime.fromtimestamp(int(roh), timezone.utc) if roh is not None
                                      else datetime.strptime(text, "%d.%m.%Y %H:%M").replace(tzinfo=WIEN))
            liste.append(dict(stufe=int(p["warnstufeid"]), art=WARN_ART.get(int(p["warntypid"]), "Wetter"),
                              von=zeit(info.get("start"), p.get("begin")), bis=zeit(info.get("end"), p.get("end"))))
        liste = [w for w in liste if w["bis"] > JETZT]
        return sorted(liste, key=lambda w: (-w["stufe"], w["von"]))
    except Exception as e:
        print(f"::warning::Amtliche Warnungen fehlen: {e}")
        return None


def warnbalken(ws):
    link = f'<a href="{WARN_SEITE}">Details bei GeoSphere Austria</a>'
    if ws is None:
        return (f'<div class="warnung unklar"><p class="breit">Die amtlichen Warnungen konnten gerade nicht geladen werden. '
                f'<a href="{WARN_SEITE}">Direkt bei GeoSphere Austria nachsehen</a></p></div>')
    wann = lambda t: f"{TAGE[t.weekday()]}, {t.day}. {t.month}., {t:%H:%M} Uhr"
    return "".join(
        f'<div class="warnung stufe{w["stufe"]}" data-bis="{int(w["bis"].timestamp())}"><p class="breit">'
        f'<strong>Amtliche Warnung vor {w["art"]}, Stufe {WARN_STUFE.get(w["stufe"], w["stufe"])}</strong> '
        f'{wann(w["von"].astimezone(WIEN))} bis {wann(w["bis"].astimezone(WIEN))}. {link}</p></div>' for w in ws) + (
        '<script>document.querySelectorAll("[data-bis]").forEach(function(e){if(Date.now()/1000>+e.dataset.bis)e.remove()})</script>' if ws else "")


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


def laufendes_jahr(heute, j=None):
    """Tageswerte eines Jahres für die Klimaseite, ohne Angabe das laufende."""
    j = j or heute.year
    try:
        t, w = hole("station/historical/klima-v2-1d", parameters="tl_mittel,tlmax,tlmin,rr",
                    station_ids=K["station_klima"], start=f"{j}-01-01", end=min(heute, date(j, 12, 31)).isoformat())
        tage = [[date.fromisoformat(z[:10]), w["tl_mittel"][n], w["tlmax"][n], w["tlmin"][n], w["rr"][n]] for n, z in enumerate(t)]
    except Exception as e:
        print(f"::warning::Werte für {j} fehlen auf der Klimaseite: {e}")
        return []
    try:
        auffuellen(tage, heute)
    except Exception as e:
        print(f"::warning::Die letzten Tage fehlen auf der Klimaseite: {e}")
    return tage


def auffuellen(tage, heute):
    """Tage, die in den Klimadaten noch fehlen (auch heute), aus den 10-Minuten-Werten rechnen. klima.js macht dasselbe."""
    fehlt = [t for t in tage if t[0] >= heute - timedelta(days=40) and None in t[2:5]]
    if not fehlt:
        return
    zeiten, w = hole("station/historical/tawes-v1-10min", parameters="TLMAX,TLMIN,RR", station_ids=K.get("station_live", "11071"),
                     start=f"{fehlt[0][0] - timedelta(days=1)}T18:00", end=f"{JETZT:%Y-%m-%dT%H:%M}")
    zeiten = [datetime.fromisoformat(x) for x in zeiten]

    def fenster(name, von, bis):
        v = [x for x, zt in zip(w[name], zeiten) if x is not None and von < zt <= bis]
        return v if len(v) >= (1 if bis > JETZT else 130) else None

    for t in fehlt:
        tag = datetime(t[0].year, t[0].month, t[0].day, tzinfo=timezone.utc)
        h = lambda n: tag + timedelta(hours=n)
        if None in t[2:4]:  # Klimatag: Temperatur von 18 bis 18 Uhr UTC
            o, u = fenster("tlmax", h(-6), h(18)), fenster("tlmin", h(-6), h(18))
            if o and u:
                t[1:4] = (max(o) + min(u)) / 2, max(o), min(u)
        if t[4] is None:  # Niederschlag von 6 bis 6 Uhr UTC
            r = fenster("rr", h(6), h(30))
            t[4] = sum(max(0, x) for x in r) if r else 0 if t[0] == heute else None


def lies(pfad):
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?(.*)", pfad.read_text("utf-8-sig").replace("\r\n", "\n"), re.S)
    if not m:
        raise SystemExit(f"{pfad.name}: Der Kopf zwischen den beiden --- fehlt.")
    return yaml.safe_load(m[1]) or {}, m[2]


def gliedern(text):
    """Einheitliche Überschriften: Wetter heute, Wetter morgen, Die Tage danach."""
    for alt, neu in (("heute", "Wetter heute"), ("morgen", "Wetter morgen"), ("(?:die )?tage danach", "Die Tage danach")):
        text = re.sub(rf"^##\s*(?:(?:das )?wetter )?{alt}\s*:?\s*$", f"## {neu}", text, flags=re.I | re.M)
    if text.strip() and not re.search(r"^## Wetter heute$", text, re.M):
        text = f"## Wetter heute\n\n{text.lstrip()}"
    return text


def mit_tagen(h, tag):
    """Hängt an die Überschriften das Datum. Das Skript macht daraus im Browser heute oder morgen."""
    for n, name in enumerate(("Wetter heute", "Wetter morgen")):
        d = tag + timedelta(days=n)
        h = h.replace(f"<h2>{name}</h2>", f'<h2 data-tag="{d}">Wetter am {TAGE[d.weekday()]}</h2>')
    return h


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
        liste.append(dict(kopf, tag=date.fromisoformat(m[1]), datei=f"{slug}.html", stamm=p.stem,
                          titel=kopf.get("titel") or datum(date.fromisoformat(m[1])),
                          html=mit_tagen(markdown.markdown(gliedern(text)), date.fromisoformat(m[1]))))
    return sorted(liste, key=lambda b: (b["tag"], b["datei"]), reverse=True)


def teilbild(name, quelle):
    """Vorschaubild fürs Teilen: das Foto im Format 1200 x 630, sonst das Standardbild."""
    if quelle:
        from PIL import Image, ImageOps
        with Image.open(ZIEL / quelle) as b:
            ImageOps.fit(b, (1200, 630)).save(ZIEL / f"teilen-{name}.jpg", quality=80)
        return f"teilen-{name}.jpg"
    return "teilen.png" if (ORT / "teilen.png").exists() else None


def schreibzeit(u):
    """Uhrzeit aus dem Kopf des Beitrags. YAML liest 6:15 ohne Anführungszeichen als Zahl 375."""
    if u is None or u == "":
        return ""
    return f", geschrieben um {u // 60}:{u % 60:02d} Uhr" if isinstance(u, int) else f", geschrieben um {esc(u)} Uhr"


def rahmen(titel, inhalt, kopf="", datei="", text=None, bild=None):
    voll = K["titel"] if titel is None else f"{titel} – {K['titel']}"
    text = text or K["untertitel"]
    og = [("og:type", "website"), ("og:site_name", K["titel"]), ("og:locale", "de_AT"),
          ("og:title", titel or K["titel"]), ("og:description", text)]
    if BASIS:
        og.append(("og:url", f"{BASIS}/{datei}"))
        if bild:
            og += [("og:image", f"{BASIS}/{bild}"), ("og:image:width", "1200"), ("og:image:height", "630")]
    meta = "".join(f'<meta property="{a}" content="{esc(b)}">' for a, b in og)
    if BASIS and bild:
        meta += '<meta name="twitter:card" content="summary_large_image">'
    if (ORT / "symbol.png").exists():
        meta += '<link rel="icon" type="image/png" href="symbol.png"><link rel="apple-touch-icon" href="symbol.png">'
    meta += (f'<link rel="manifest" href="app.webmanifest"><meta name="apple-mobile-web-app-title" content="{esc(APPNAME)}">'
             '<meta name="theme-color" content="#d6e4e4">')
    return f"""<!DOCTYPE html>
<html lang="de-AT"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(voll)}</title><meta name="description" content="{esc(text)}">{meta}
<link rel="stylesheet" href="stil.css"><link rel="alternate" type="application/atom+xml" href="feed.xml" title="{esc(K['titel'])}">
</head><body>
<header><div class="breit oben"><a class="marke" href="index.html">{esc(K['titel'])}</a>
<nav>{KLIMALINK}<a href="archiv.html">Archiv</a><a href="ueber.html">Über</a><a href="https://warnungen.zamg.at">Amtliche Warnungen</a></nav></div>{kopf}</header>
<main class="breit">{inhalt}</main>
<footer><div class="breit"><p>Messwerte und Warnungen: <a href="https://data.hub.geosphere.at">GeoSphere Austria</a>, <a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, bearbeitet</p>
<p><a href="impressum.html">Impressum</a><a href="datenschutz.html">Datenschutz</a><a href="feed.xml">RSS</a></p></div></footer>{APPSKRIPT}{ZAEHLSKRIPT}
</body></html>"""


def foto(quellen, name):
    """Verkleinert das erste vorhandene Foto und entfernt dabei alle Metadaten (auch den Ort)."""
    q = next((p for ort, stamm in quellen for p in sorted(ort.glob("*"))
              if p.stem.lower() == stamm.lower() and p.suffix.lower() in FOTOARTEN), None)
    if not q:
        return None
    try:
        from PIL import Image, ImageOps
        import pillow_heif
        pillow_heif.register_heif_opener()
        with Image.open(q) as roh:
            bild = ImageOps.exif_transpose(roh).convert("RGB")
        bild.thumbnail((2000, 2000))
        sauber = Image.new("RGB", bild.size)
        sauber.paste(bild)
        sauber.save(ZIEL / f"{name}.jpg", quality=82, progressive=True)
        return f"{name}.jpg"
    except Exception as e:
        print(f"::warning::Foto {q.name} konnte nicht verwendet werden: {e}")


ALTER_JS = """(function(){var t=document.getElementById("mz");if(t&&Date.now()-new Date(t.dateTime)>108e5)t.textContent="Messwert ist älter als drei Stunden"})();"""


def tal_html(tal, zeit):
    return f'<p class="wert tal"><strong id="temperatur">{tal}</strong><span>Station Waidhofen, {K["hoehe_tal"]} m<br><span id="messzeit">{zeit}</span></span></p>'


def datenschutz(text):
    """Nennt in der Datenschutzerklärung die Server, von denen die Startseite Daten lädt."""
    text = text.replace(", zählt keine Besuche und lädt keine Inhalte von anderen Servern nach.",
                        "." if ZAEHLER else " und zählt keine Besuche.")
    grund = ("Dabei wird deine IP-Adresse dorthin übertragen. Rechtsgrundlage ist das berechtigte Interesse, "
             "das aktuelle Wetter zu zeigen (Art. 6 Abs. 1 lit. f DSGVO).\n\n")
    hinweis = ("**Messwerte und Warnungen:** Startseite und Klimaseite laden sie direkt von den Servern der GeoSphere Austria. " + grund)
    if K.get("webcam"):
        hinweis += "**Webcam:** Das Bild auf der Startseite kommt direkt vom Server der Stadt Waidhofen a/d Ybbs. " + grund
    if ZAEHLER:
        hinweis += ("**Besucherzählung:** Die Seite zählt mit [GoatCounter](https://www.goatcounter.com/help/privacy), wie oft sie besucht wird. "
                    "Dafür werden die aufgerufene Seite, die verweisende Seite, Browser, Betriebssystem, Sprache, Bildschirmbreite und ungefähre Herkunft (Land oder Region) erfasst und nur als Summen gespeichert. "
                    "Es werden keine Cookies gesetzt. Deine IP-Adresse wird übertragen und höchstens 8 Stunden im Arbeitsspeicher verwendet, um wiederholte Aufrufe zu erkennen, aber nicht dauerhaft gespeichert. Die Server stehen in Deutschland und Finnland. "
                    "Rechtsgrundlage ist das berechtigte Interesse zu wissen, wie viele Menschen die Seite nutzen (Art. 6 Abs. 1 lit. f DSGVO).\n\n")
    return text.replace("**E-Mail:**", hinweis + "**E-Mail:**", 1) if "**E-Mail:**" in text else text + "\n\n" + hinweis


def buehne(l, b, bild):
    tal = f"{zahl(l['tl'])} °C" if l else "Kein Messwert"
    zeit = (f'<time id="mz" datetime="{l["zeit"].isoformat()}">gemessen um {l["zeit"].astimezone(WIEN):%H:%M} Uhr</time>'
            if l else "Station derzeit nicht erreichbar")
    text = esc((b or {}).get("foto_text") or "")
    img = f'<img src="{bild}" alt="{text}">' if bild else ""
    if K.get("webcam"):
        # Faellt die Webcam aus, erscheint stattdessen das Foto (oder nur die Farbflaeche).
        ersatz = f"this.onerror=null;this.src='{bild}'" if bild else "this.closest('figure').remove()"
        return f"""<div class="buehne webcam"><div class="breit"><figure>
<img id="cam" src="{WEBCAM}" width="1920" height="1080" alt="Aktueller Blick vom Schlossturm über Waidhofen an der Ybbs" onerror="{ersatz}">
<figcaption>Blick vom Schlossturm. Webcam: <a href="{WEBCAM_SEITE}">Stadt Waidhofen a/d Ybbs</a></figcaption></figure>
<div class="werte">{tal_html(tal, zeit)}</div></div></div>
<script>{ALTER_JS}
(function(){{function neu(){{var c=document.getElementById("cam");if(c&&!document.hidden&&c.src.indexOf("{WEBCAM}")===0)c.src="{WEBCAM}?t="+Math.floor(Date.now()/3e5)}}neu();setInterval(neu,3e5);document.addEventListener("visibilitychange",neu)}})()</script>"""
    return f"""<div class="buehne{' mitfoto' if bild else ''}">{img}
<div class="breit werte">{tal_html(tal, zeit)}</div></div>
<script>{ALTER_JS}</script>"""


def weisst_du_noch(tag):
    pfad = ORT / "erinnerungen.yml"
    alle = (yaml.safe_load(pfad.read_text("utf-8")) or []) if pfad.exists() else []
    teile = []
    for e in sorted(alle, key=lambda e: str(e["datum"])):
        d = date.fromisoformat(str(e["datum"]))
        if (d.month, d.day) != (tag.month, tag.day) or d.year >= tag.year:
            continue
        n = tag.year - d.year
        q = f' <a href="{esc(e["quelle"])}">Quelle</a>' if e.get("quelle") else ""
        teile.append(f'<p><strong>Vor {"einem Jahr" if n == 1 else f"{n} Jahren"}, {d.year}:</strong> {esc(e["text"])}{q}</p>')
    return f'<section class="noch"><h2>Weißt du noch?</h2>{"".join(teile)}</section>' if teile else ""


def messwerte(l):
    if not l:
        return ""
    z = []
    if l["tmin"] is not None:
        z += [("Tiefstwert", f"{zahl(l['tmin'])} °C"), ("Höchstwert", f"{zahl(l['tmax'])} °C")]
    if l["rr"] is not None:
        z.append(("Niederschlag", f"{zahl(l['rr'])} mm"))
    links = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in z)
    j = []
    if l["rf"] is not None: j.append(("Luftfeuchte", f"{zahl(l['rf'], 0)} %"))
    if l["ffx"] is not None: j.append(("Windspitze", f"{zahl(l['ffx'] * 3.6, 0)} km/h"))
    if l["p"] is not None: j.append(("Luftdruck auf Meereshöhe", f"{zahl(l['p'], 0)} hPa"))
    jetzt = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in j)
    return (f"<section><h2>Letzte Messung ({l["zeit"].astimezone(WIEN):%H:%M} Uhr)</h2><dl>{jetzt}</dl></section>"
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
    z = [("Tiefstwert", f"{zahl(w['tlmin'])} °C"), ("Höchstwert", f"{zahl(w['tlmax'])} °C")]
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


TAGE_JS = """<script>(function(){var f=function(n){return new Date(Date.now()+n*864e5).toLocaleDateString("sv-SE",{timeZone:"Europe/Vienna"})},h=f(0),m=f(1);
document.querySelectorAll("[data-tag]").forEach(function(e){var t=e.dataset.tag,w=e.textContent.replace("Wetter am ","");if(t===h)e.textContent="Wetter heute, "+w;if(t===m)e.textContent="Wetter morgen, "+w});
document.querySelectorAll("[data-kurz]").forEach(function(e){if(e.dataset.kurz===h)e.textContent="Heute"});
document.querySelectorAll("[data-alt]").forEach(function(e){e.hidden=e.dataset.alt>=h})})()</script>"""


def artikel(b, seite, h="h1", start=False):
    alt = (f'<p class="alt" data-alt="{b["tag"]}" hidden>Diese Vorhersage ist vom {datum(b["tag"], False)}. '
           f'Für heute gibt es noch keine neue.</p>') if start else ""
    return (f'<div class="spalten"><article>{alt}<p class="datum">{datum(b["tag"])}{schreibzeit(b.get("uhrzeit"))}</p><{h}>{esc(b["titel"])}</{h}>'
            f'{symbole.uebersicht(b.get("uebersicht"), b["tag"])}{b["html"]}{weisst_du_noch(b["tag"])}</article>'
            f"<aside>{seite}</aside></div>{TAGE_JS}")


def feed(bs):
    url = BASIS
    zeit = lambda d: datetime(d.year, d.month, d.day, 6, tzinfo=WIEN).isoformat()
    e = "".join(f'<entry><title>{esc(b["titel"])}</title><id>{url}/{b["datei"]}</id><link href="{url}/{b["datei"]}"/>'
                f'<updated>{zeit(b["tag"])}</updated><content type="html">{esc(b["html"])}</content></entry>' for b in bs[:15])
    return (f'<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>{esc(K["titel"])}</title>'
            f'<id>{url}/</id><link href="{url}/"/><link rel="self" href="{url}/feed.xml"/><author><name>{esc(K["name"])}</name></author>'
            f'<updated>{zeit(bs[0]["tag"]) if bs else JETZT.isoformat()}</updated>{e}</feed>')


def main():
    shutil.rmtree(ZIEL, ignore_errors=True)
    ZIEL.mkdir()
    # Kennzahl an stil.css, live.js und klima.js: Nach einer Änderung lädt der Browser die neue Datei statt der gespeicherten.
    kennung = {n: hashlib.md5((ORT / n).read_bytes()).hexdigest()[:8] for n in ("stil.css", "live.js", "klima.js") if (ORT / n).exists()}

    def schreib(n, s):
        for d, k in kennung.items():
            s = s.replace(f'="{d}"', f'="{d}?v={k}"')
        (ZIEL / n).write_text(s, "utf-8")

    bs, l = beitraege(), live()
    heute = JETZT.astimezone(WIEN).date()
    werte = frueher([heute] + [b["tag"] for b in bs])
    neu = bs[0] if bs else None
    seite = f'<div id="messwerte">{messwerte(l)}</div><div id="damals">' + damals(heute, werte) + "</div>"
    if neu:
        inhalt = artikel(neu, seite, start=True)
        if bs[1:]:
            inhalt += f"<section class='weitere'><h2>Frühere Beiträge</h2>{liste(bs[1:4])}<p><a href='archiv.html'>Alle Beiträge im Archiv</a></p></section>"
    else:
        inhalt = f"<h1>Bald geht es los</h1>{seite}"
    titelbild = foto([(ORT, "titelbild"), (ORT / "beitraege", "titelbild")], "titelbild")
    for b in bs:
        b["foto"] = foto([(ORT / "beitraege", b["stamm"])], b["datei"][:-5])
        kopf = ""
        if b["foto"]:
            kopf = f'<div class="nurfoto"><img src="{b["foto"]}" alt="{esc(b.get("foto_text") or "")}"></div>'
        schreib(b["datei"], rahmen(b["titel"], artikel(b, damals(b["tag"], werte)), kopf, b["datei"],
                                   f'Vorhersage vom {datum(b["tag"])}', teilbild(b["datei"][:-5], b["foto"] or titelbild)))
    bild = (neu and neu["foto"]) or titelbild
    if (ORT / "live.js").exists():
        inhalt += f'<script src="live.js" data-station="{esc(K.get("station_live", "11071"))}" data-klima="{esc(K["station_klima"])}" data-jahre="{K["jahre_zurueck"]}" data-trocken="{int(bool(K["minus_eins_ist_trocken"]))}"></script>'
    schreib("index.html", rahmen(None, inhalt, f'<div id="warnungen">{warnbalken(warnungen())}</div>' + buehne(l, neu, bild), "",
                                 neu and neu["titel"], teilbild("start", bild)))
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
        if p.stem == "datenschutz":
            text = datenschutz(text)
        schreib(f"{p.stem}.html", rahmen(kopf["titel"], f'<article><h1>{esc(kopf["titel"])}</h1>{markdown.markdown(text)}</article>'))
    if KLIMALINK:
        import klimaseite
        schreib("klima.html", rahmen("Klima", klimaseite.seite(laufendes_jahr(heute), K.get("station_live", "11071"), K["station_klima"], lambda j: laufendes_jahr(heute, j)), datei="klima.html",
                                     text="Wie sich das Klima in Waidhofen an der Ybbs verändert hat"))
    schreib("feed.xml", feed(bs))
    schreib("app.webmanifest", app())
    for n in ("stil.css", "live.js", "klima.js", "symbol.png", "symbol-gross.png", "teilen.png"):
        if (ORT / n).exists():
            shutil.copy(ORT / n, ZIEL)
    print(f"Fertig: {len(bs)} Beiträge, Livewerte {'ja' if l else 'nein'}, Klimatage {len(werte)}")


if __name__ == "__main__":
    main()
