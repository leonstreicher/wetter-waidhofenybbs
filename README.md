# Wetter in Waidhofen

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
    berg_hoehe: 1100
    berg_temperatur: 4
    ---

    Dein Text.

    ## Heute

    ...

Bergtemperatur leer lassen, wenn du keine hast. Mit der Zeile `entwurf: true` im Kopf bleibt ein Beitrag unsichtbar. Den Beispielbeitrag vor dem Start löschen.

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

- Die Messwerte werden etwa alle 30 Minuten neu geholt, GitHub startet das manchmal verspätet.
- Ohne Änderung im Repository schaltet GitHub den Zeitplan nach 60 Tagen ab. Ein neuer Beitrag genügt, damit das nicht passiert.
- Am eigenen Computer testen: `pip install markdown pyyaml`, dann `python bauen.py`. Das Ergebnis liegt in `fertig/`.
