# Wetter in Waidhofen an der Ybbs

## Online stellen (einmalig)

1. Auf github.com ein Konto anlegen und ein neues, **öffentliches** Repository erstellen, z. B. `wetter-waidhofen`. Der Hauptzweig muss `main` heißen.
2. Unter **Settings → Pages → Source** „GitHub Actions“ auswählen.
3. In `einstellungen.yml` die E-Mail-Adresse eintragen, Impressum und Datenschutz in `seiten/` durchlesen.
4. **Add file → Upload files**: den gesamten Inhalt dieses Ordners hineinziehen und speichern.
   Der Ordner `.github` ist auf manchen Computern versteckt (Mac: Cmd+Shift+Punkt). Fehlt er nach dem Hochladen, lege über **Add file → Create new file** die Datei `.github/workflows/veroeffentlichen.yml` an und kopiere den Inhalt hinein.
5. Unter **Actions** siehst du, ob es geklappt hat. Danach steht die Adresse unter **Settings → Pages**.

## Jeden Morgen schreiben

**beitraege → Add file → Create new file**, Dateiname ist das Datum, z. B. `2026-12-27.md`:

    ---
    titel: "Föhnig und mild, am Abend Regen"
    ---

    ## Wetter heute

    ...

    ## Wetter morgen

    ...

Mit der Zeile `entwurf: true` im Kopf bleibt ein Beitrag unsichtbar. Den Beispielbeitrag vor dem Start löschen.

Mit `uhrzeit: "6:15"` im Kopf steht beim Beitrag, wann du ihn geschrieben hast.

Die Kurzübersicht für bis zu drei Tage kommt auch in den Kopf, erste Zeile ist der Tag des Beitrags. Reihenfolge: Symbol, Tiefstwert, Höchstwert.

    uebersicht:
      - wolkig, 2, 8
      - regen, 1, 5
      - schnee, -2, 1

Symbole: sonnig, heiter, wolkig, nebel, regen, schauer, gewitter, schnee, schneeregen.

Schreib als Überschriften `## Wetter heute` und `## Wetter morgen`. Die Seite ergänzt den Wochentag und passt „heute“ und „morgen“ an, wenn der Beitrag älter wird.

## Warnungen

Messwerte und amtliche Warnungen lädt `live.js` direkt beim Öffnen der Startseite und danach alle 10 Minuten.

## Symbol und Vorschau

`symbol.png` ist das Zeichen im Browser-Tab. `teilen.png` erscheint beim Teilen des Links, wenn es kein Foto gibt.

## Klimaseite

Die Werte des laufenden Jahres holt `klima.js` beim Öffnen der Klimaseite, der heutige Tag zählt vorläufig mit. Tage, die in den Klimadaten noch fehlen, werden aus den 10-Minuten-Werten gerechnet (Temperatur von 18 bis 18 Uhr UTC, Niederschlag von 6 bis 6 Uhr UTC, wie bei den Klimadaten). Vergleichswerte und Jahresliste stehen in `klima.json`, dort kommt einmal im Jahr das abgelaufene Jahr dazu (`jahre`, `kurve`, und der Text in `rueckblick`). Fehlt es noch, rechnet die Seite das letzte volle Jahr selbst aus den Tageswerten, nur der Rückblick erscheint dann nicht.

So wurde gerechnet: Die Station stand bis 1988 auf 365 m, bis 2004 am Hang auf 421 m und steht heute auf 384 m. Am Hang war es rund 1 Grad kühler. Die Temperaturen von August 1989 bis 2006 sind deshalb nach dem Vergleich mit Kremsmünster und Wien angepasst (Klimamittel 1991–2020: 10,3 °C, ohne Anpassung 9,9 °C). Bei Lücken zählt für jeden Kalendertag das Mittel der vorhandenen Jahre. Der Wert von 39,3 °C am 5. Juli 1950 ist fraglich (Kremsmünster 33,3 °C, Wien 34,8 °C) und gilt nicht als Rekord.

## Fotos

- **Titelbild:** Foto `titelbild.jpg` nennen und im Hauptverzeichnis hochladen.
- **Foto zu einem Beitrag:** wie den Beitrag nennen, z. B. `2026-12-27.jpg`, und im Ordner `beitraege` hochladen.

Die Website zeigt eine verkleinerte Kopie ohne Metadaten. Das Original im Repository ist aber öffentlich, samt Aufnahmeort. Vor dem Hochladen den Standort entfernen.

## Webcam

Mit der Zeile `webcam: true` in `einstellungen.yml` zeigt die Startseite die Webcam der Stadt vom Stadtturm. Vorher die Stadt um Erlaubnis fragen. Fällt die Webcam aus, erscheint das Titelbild. Die Datenschutzerklärung wird automatisch ergänzt.

## Weißt du noch?

Ereignisse stehen in `erinnerungen.yml` und erscheinen jedes Jahr am passenden Tag am Ende des Beitrags.

## Eigene Domain verbinden

1. Domain bei einem Registrar kaufen.
2. Zuerst in GitHub: **Settings → Pages → Custom domain** die Domain eintragen und speichern.
3. Dann beim Registrar im DNS-Bereich eintragen (alte A/AAAA-Einträge der Domain löschen):

| Typ | Name | Wert |
|---|---|---|
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| CNAME | www | DEIN-GITHUB-NAME.github.io |

4. Bis zu 24 Stunden warten, dann **Enforce HTTPS** anhaken.

## Gut zu wissen

- GitHub baut die Seite automatisch nur alle paar Stunden neu. Die Messwerte sind trotzdem aktuell, weil sie der Browser selbst holt.
- Ohne Änderung im Repository schaltet GitHub den Zeitplan nach 60 Tagen ab. Ein neuer Beitrag genügt, damit das nicht passiert.
- Am eigenen Computer testen: `pip install -r requirements.txt`, dann `python bauen.py`. Das Ergebnis liegt in `fertig/`.

## Besucher zählen

In `einstellungen.yml` bei `zaehler` den Kurznamen von goatcounter.com eintragen, zum Beispiel `zaehler: "wetter-waidhofen"`. Der Datenschutztext passt sich selbst an. Die Zahlen stehen unter `https://KURZNAME.goatcounter.com`.
