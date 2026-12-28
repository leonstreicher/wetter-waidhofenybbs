"""Baut die Seite "Klima in Waidhofen" aus klima.json (Jahres- und Verlaufswerte, einmal im Jahr ergänzen)."""
import html, json
from datetime import date, timedelta
from pathlib import Path

MONL = "Jänner Februar März April Mai Juni Juli August September Oktober November Dezember".split()
MON = "Jän Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez".split()
ALT, NEU = (1961, 1990), (1991, 2020)  # übliche 30-Jahres-Mittel
z = lambda x, n=1: f"{x:.{n}f}".replace(".", ",").replace("-", "−")
e = html.escape


def achsen(W, H, L, R, O, U, ticks, y, einheit):
    s = "".join(f'<line class="gitter" x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                f'<text class="achse" x="{L - 8}" y="{y(t) + 5:.1f}" text-anchor="end">{z(t, 0)}</text>' for t in ticks)
    return s + f'<text class="achse" x="0" y="14">{einheit}</text>'


def rahmen_svg(W, H, inhalt, name):
    return f'<div class="dia"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{e(name)}">{inhalt}</svg><p class="wert-info" aria-live="polite"></p></div>'


def treffer(x, b, O, h, text):
    return f'<rect class="treffer" tabindex="0" x="{x:.1f}" y="{O}" width="{b:.1f}" height="{h}" data-t="{e(text)}" aria-label="{e(text)}"/>'


def jahrzehnte(Z, heuer):
    """Durchschnittstemperatur je Jahrzehnt in °C, Balken ab null, jeder Wert steht dabei."""
    saeulen = [(f"{str(a)[2:]}er", z(t), t, "saeule", f"{a}er-Jahre: {z(t)} °C")
               for a, t, _ in Z]
    if heuer:
        saeulen.append((str(heuer[0]), z(heuer[1]), heuer[1], "saeule jetzt", f"{heuer[0]}: {z(heuer[1])} °C"))
    W, H, O, U = 680, 280, 26, 32
    s0 = W / len(saeulen)
    g = H - U
    oben = max(x[2] for x in saeulen)
    y = lambda t: O + (oben - t) / oben * (g - O)
    s = f'<line class="null" x1="0" x2="{W}" y1="{g}" y2="{g}"/>'
    for i, (n, w, t, k, lang) in enumerate(saeulen):
        cx, b, o = s0 * (i + .5), min(40, s0 - 14), y(t)
        ids = (f' id="k-jahr" data-g="{g}" data-o="{O}" data-oben="{oben}"', ' id="k-jahr-t"') if "jetzt" in k else ("", "")
        s += (f'<path class="{k}"{ids[0]} d="M{cx - b / 2:.1f} {g}V{o + 4:.1f}q0-4 4-4h{b - 8:.1f}q4 0 4 4V{g}Z"/>'
              f'<text class="marke-t"{ids[1]} x="{cx:.1f}" y="{o - 8:.1f}" text-anchor="middle">{w}</text>'
              f'<text class="achse" x="{cx:.1f}" y="{H - 8}" text-anchor="middle">{n}</text>')
    name = "Durchschnittstemperatur pro Jahrzehnt: " + "; ".join(x[4] for x in saeulen)
    return f'<div class="dia"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{e(name)}">{s}</svg></div>'


def vergleich(MW, jahr, heuer):
    """Früher, heute und heuer als kleine Balken nebeneinander."""
    s = ""
    for name, was, k in (("Hitzetage", "mindestens 30 °C", "hitze"), ("Sommertage", "mindestens 25 °C", "sommer"), ("Frosttage", "Tiefstwert unter 0 °C", "frost")):
        zeilen = [(f"{ALT[0]}–{ALT[1]}", MW[0][k], "frueh"), (f"{NEU[0]}–{NEU[1]}", MW[1][k], "neu")]
        if heuer:
            zeilen.append((str(jahr), heuer[k], "jetzt"))
        top = max(w for _, w, _ in zeilen) or 1
        s += f'<section class="paar" id="k-{k}"><h3>{name} <small>{was}</small></h3>' + "".join(
            f'<div data-w="{w}"><span>{n}</span><i class="b-{c}" style="width:{w / top * 100:.1f}%"></i><b>{w:.0f}</b></div>' for n, w, c in zeilen) + "</section>"
    return s


def jahrestag(d):
    """Tag im Jahr ohne Schalttag, damit alle Jahre gleich lang sind."""
    return date(2025, d.month, 28 if (d.month, d.day) == (2, 29) else d.day).timetuple().tm_yday


def ueblich(V, tag, spalte):
    """Mittelwert bis zu einem Tag, zwischen den Wochenwerten interpoliert."""
    for a, b in zip(V, V[1:]):
        if a[0] <= tag <= b[0]:
            return a[spalte] + (b[spalte] - a[spalte]) * (tag - a[0]) / (b[0] - a[0])
    return V[-1][spalte]


def niederschlag(tage, V):
    """tage: Liste (datum, mittel, max, min, regen) des laufenden Jahres."""
    regen = [t for t in tage if t[4] is not None]
    if len(regen) < 14:
        return ""
    jahr, summe, kurve = regen[0][0].year, 0, {}
    for t in regen:
        summe += max(0, t[4])
        kurve[jahrestag(t[0])] = summe
    ende = regen[-1][0]
    soll = ueblich(V, jahrestag(ende), 1)
    tg = lambda d: f"{d.day}. {MONL[d.month - 1]}"
    pro = round((summe / soll - 1) * 100)
    vergl = "genau so viel wie üblich" if pro == 0 else f"{abs(pro)} % {'mehr' if pro > 0 else 'weniger'} als üblich"
    W, H, L, R, O, U = 680, 330, 44, 14, 30, 30
    oben = 1200 if summe <= 1200 else 1600 if summe <= 1600 else 2000
    x = lambda t: L + (t - 1) / 364 * (W - L - R)
    y = lambda v: O + (oben - v) / oben * (H - O - U)
    s = achsen(W, H, L, R, O, U, range(0, oben + 1, 300 if oben == 1200 else 400), y, "mm")
    for k, c in ((2, "m-frueh"), (1, "m-alt")):
        s += f'<polyline class="{c}" points="' + " ".join(f"{x(v[0]):.1f},{y(v[k]):.1f}" for v in V) + '"/>'
    s += '<polyline class="heuer" id="k-regen" data-oben="' + str(oben) + '" points="' + " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in kurve.items()) + '"/>'
    lt = max(kurve)
    s += f'<circle class="punkt" id="k-punkt" r="5" cx="{x(lt):.1f}" cy="{y(summe):.1f}"/>'
    for m in range(12):
        mitte = date(2025, m + 1, 15).timetuple().tm_yday
        s += f'<text class="achse" x="{x(mitte):.1f}" y="{H - 6}" text-anchor="middle">{MON[m]}</text>'
    b = x(8) - x(1)
    for v in V:
        tag = min(v[0], lt) if v[0] - lt < 7 else v[0]
        d = date(2025, 1, 1) + timedelta(tag - 1)
        ist = kurve.get(tag) if tag <= lt else None
        if ist is None and tag <= lt:
            ist = max((w for t, w in kurve.items() if t <= tag), default=0)
        text = f"{tg(d)}: " + (f"{jahr} {ist:.0f} mm, " if ist is not None else "") + f"{NEU[0]}–{NEU[1]} {ueblich(V, tag, 1):.0f} mm, {ALT[0]}–{ALT[1]} {ueblich(V, tag, 2):.0f} mm"
        s += treffer(max(L, x(v[0]) - b / 2), b, O, H - O - U, text)
    leg = (f'<p class="legende"><span><i class="l-neu"></i>{jahr}</span><span><i class="l-alt"></i>Mittel {NEU[0]}–{NEU[1]}</span>'
f'<span><i class="l-frueh"></i>Mittel {ALT[0]}–{ALT[1]}</span></p>')
    return (f'<h2>Niederschlag {jahr}</h2><p><span id="k-regentext">Bis {tg(ende)} sind {summe:.0f} mm gefallen, {vergl}.</span> In einem ganzen Jahr sind es im Mittel {V[-1][1]} mm.</p>'
            f'{leg}{rahmen_svg(W, H, s, f"Aufsummierter Niederschlag {jahr} im Vergleich zum Mittel")}')


def rekorde(liste, tage):
    """Rekorde aus klima.json, ergänzt um neue Rekorde des laufenden Jahres."""
    erg = []
    for (name, wert, wann), (i, vz, n, einheit) in zip(liste, ((2, 1, 1, " °C"), (3, -1, 1, " °C"), (4, 1, 0, " mm"))):
        alt = zahlwert(wert)
        da = [t for t in tage if t[i] is not None]
        t = max(da, key=lambda t: t[i] * vz) if da else None
        if t and (round(t[i], n) - alt) * vz > 0:
            wert, wann = z(t[i], n) + einheit, f"{t[0].day}. {MONL[t[0].month - 1]} {t[0].year}"
        erg.append((name, wert, wann))
    return erg


def zahlwert(text):
    return float(text.split()[0].replace(",", ".").replace("−", "-"))


def skript(d, jahr, station, klima):
    """Daten für klima.js, das die Seite beim Öffnen auf den heutigen Stand bringt."""
    daten = dict(verlauf=[v[:3] for v in d["verlauf"]], namen=[f"{a}–{b}" for a, b in (ALT, NEU)], rekorde=[zahlwert(r[1]) for r in d["rekorde"]])
    return (f'<script src="klima.js" data-jahr="{jahr}" data-station="{e(station)}" data-klima="{e(klima)}" '
            f'data-daten="{e(json.dumps(daten, ensure_ascii=False, separators=(",", ":")))}"></script>')


def seite(tage=(), station="11071", klima="101"):
    d = json.loads((Path(__file__).parent / "klima.json").read_text("utf-8"))
    MW = [d["mittel"][f"{a}-{b}"] for a, b in (ALT, NEU)]
    Z = d["jahrzehnte"]
    warm = [t for t in tage if None not in t[1:4]]
    jahr = warm[0][0].year if warm else None
    heuer = dict(hitze=sum(t[2] >= 30 for t in warm), sommer=sum(t[2] >= 25 for t in warm), frost=sum(t[3] < 0 for t in warm)) if len(warm) >= 14 else None
    temp = (jahr, sum(t[1] for t in warm) / len(warm)) if len(warm) >= 350 else None  # erst, wenn das Jahr fast voll ist
    stand = f' Für {jahr} sind die Tage <span id="k-stand">bis {warm[-1][0].day}. {MONL[warm[-1][0].month - 1]}</span> gezählt.' if heuer else ""
    rek = "".join(f"<div><dt>{a}</dt><dd>{b}<small>{c}</small></dd></div>" for a, b, c in rekorde(d["rekorde"], tage))
    return f"""<article class="klima"><h1>Klima in Waidhofen an der Ybbs</h1>
<p class="gross">Waidhofen ist wärmer geworden: Im Klimamittel 1961–1990 hatte es {z(MW[0]["temp"])} °C, im Klimamittel 1991–2020 waren es {z(MW[1]["temp"])} °C.</p>
<h2>Durchschnittstemperatur pro Jahrzehnt</h2>
<p class="hinweis">in °C, über Tag, Nacht und alle Jahreszeiten</p>{jahrzehnte(Z, temp)}
<h2>Was das bedeutet</h2>
<p>Durchschnittliche Anzahl der Tage pro Jahr.{stand}</p>{vergleich(MW, jahr, heuer)}
{niederschlag(tage, d["verlauf"])}
<h2>Rekorde</h2><dl class="rekorde">{rek}</dl>
</article><script>document.querySelectorAll(".dia").forEach(function(d){{var p=d.querySelector(".wert-info"),z=function(ev){{var t=ev.target.dataset&&ev.target.dataset.t;if(t)p.textContent=t}};if(!p)return;["pointerover","focusin","click"].forEach(function(n){{d.addEventListener(n,z)}})}})</script>{skript(d, jahr, station, klima) if heuer else ""}"""
