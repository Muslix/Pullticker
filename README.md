# Pullticker

[English](README.en.md) · [Windows-Anleitung](docs/installation.md) · [Schnellstart](#schnellstart) · [OBS verbinden](#obs-verbinden) · [Lizenz](LICENSE) · [Hinweise](NOTICE)

Pullticker erkennt Pokémon-Sammelkarten aus einer OBS-Quelle oder einer eigenen Aufnahme. Python bestätigt Treffer über mehrere Bilder, zählt Pulls und rechnet den Einkauf gegen den geschätzten Kartenwert. Das transparente Overlay zeigt die aktuelle Karte und die Bilanz.

![Screenshot der Testseite: Pikachu ist erkannt und eingerahmt, daneben stehen Preis, Hit und Bilanz](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest.png)

**Overlay über dem Video**

![Das Overlay zählt während des Openings Karten, Wert und Bilanz mit](https://github.com/Muslix/Pullticker/releases/download/bilder/opening.gif)

**Bedienseite mit den gezählten Pulls**

![Screenshot der OBS-Bedienseite mit Einkauf, Bilanz und den letzten Pulls](https://github.com/Muslix/Pullticker/releases/download/bilder/bedienseite.png)

<sub>Screenshots der laufenden App. Das Video ist nachgestellt, Erkennung und Preise sind echt (Cardmarket-Trend vom 12.12.2026). Kartenmotive: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker ist ein unabhängiges Projekt und weder mit diesen Unternehmen verbunden noch von ihnen unterstützt.</sub>

## Schnellstart

**Neu hier? Die [Anleitung für Windows](docs/installation.md) führt Schritt für Schritt bis zum fertigen OBS-Overlay. Sie erklärt auch, wie du Karten und Preise für deine Packs lädst.**

Für Windows x64, Linux x86-64 und WSL2. Installiere [uv](https://docs.astral.sh/uv/) oder Python 3.13 mit venv und pip. Unter Windows benötigt die Python-Variante den Launcher `py`. Entpacke die ZIP und öffne ein Terminal im Projektordner.

**Windows · PowerShell**

```powershell
.\setup.cmd
.\start.cmd
```

**Linux und WSL2**

```sh
./setup.sh
./start.sh
```

Das Setup legt eine virtuelle Umgebung an und lädt 376 englische Karten aus **151** und **Burning Shadows** von [TCGdex](https://tcgdex.dev/). Bei einer Unterbrechung denselben Befehl wiederholen. Danach genügt der Startbefehl.

**Deutsche Karten oder weitere Sets?** Beende Pullticker mit Strg + C. Für deutsches 151 genügt `.\setup.cmd --sets sv03.5-de` unter Windows oder `./setup.sh --sets sv03.5-de` unter Linux und WSL2. [Weitere Sets auswählen](#sets-auswählen).

Öffne [Pullticker](http://127.0.0.1:8767) im Browser auf demselben Rechner. Die Oberfläche folgt der Browsersprache. Oben rechts kannst du zwischen Deutsch und Englisch wechseln. Die Seite lädt dabei neu. Wähle die Sprache am besten vor der Videowiedergabe.

**Jede Quelle führt eine eigene Bilanz.** Wähle den passenden Bereich, trage dort deinen Einkauf ein und klicke auf „Übernehmen“.

- **Lokaler Test** öffnet eigene Videos lokal. Unter „Bildquelle und Overlay“ den Ausschnitt anpassen. Eine einzelne, möglichst große Karte in einem annähernd quadratischen Bereich funktioniert am besten. Die erste Aufnahme nutzt die vorbereitete Sitzung. Weitere Dateien bekommen eine eigene Bilanz und einen eigenen Overlay-Link. Beim erneuten Öffnen derselben Datei lädt der Server die zugehörigen Pulls. Der Browser berechnet dafür eine Kennung aus Dateiname, Größe, Änderungszeit und Auszügen von Anfang und Ende. Der Dateiname bleibt lokal im Browser.
- **YouTube & Twitch** nutzt die offiziellen Player. Verwende nur Inhalte, die du nutzen darfst. Falls „Hier abspielen“ verfügbar ist, bestätige die Freigabe des aktuellen Pullticker-Tabs und halte den Player sichtbar. Analysiert wird nur der Player. Alternativ öffnet „Video öffnen“ einen zweiten Tab. Starte dort die Wiedergabe und wähle in Pullticker „Tab freigeben“ und den Videotab. Bei gesperrter Einbettung hilft „Beim Anbieter öffnen“. Geschützte Inhalte können schwarz bleiben. Der Browser kontaktiert den Anbieter. Die Analyse erhält weder Ton noch Videolink und speichert keine Aufnahme. „Freigabe beenden“ beendet die Analyse. Setze die Sitzung `links` vor einem neuen Opening zurück.
- **OBS** verbindet die Kartenkamera und zeigt Treffer und Bilanz. Der Server arbeitet auch bei geschlossenem Browser weiter.

Eine Vorschau des Overlays mit Beispieldaten gibt es unter `http://127.0.0.1:8767/overlay?demo=1`.

## GPU und CPU

Bei einer verfügbaren NVIDIA-GPU installiert das Setup die optionale CUDA-Unterstützung. Pullticker bevorzugt die GPU bei jeder Bildquelle, auch im kleinen Katalog. Die Suche wird beim Start getestet. Unter Linux und WSL2 kann zusätzlich CV-CUDA die Bildmerkmale bestimmen. Unter nativem Windows übernimmt OpenCV diesen Teil auf der CPU. Bei Treiberproblemen fällt der betroffene Schritt auf die CPU zurück. Ein Neustart prüft die GPU erneut.

Der Rechenstatus unter `http://127.0.0.1:8767/compute.json` zeigt Merkmalserkennung (`features`) und Kartensuche (`search`) getrennt. Für reinen CPU-Betrieb vor Setup und Start in PowerShell `$env:PULLTICKER_GPU="0"` oder in der Shell `export PULLTICKER_GPU=0` setzen.

## OBS verbinden

1. In OBS unter Werkzeuge den [WebSocket-Server](https://obsproject.com/kb/remote-control-guide) mit Passwort aktivieren. In OBS eine einzelne Kamera oder Medienquelle ohne Overlay als Eingang verwenden.
2. Öffne [OBS verbinden](http://127.0.0.1:8767/?obs) in Pullticker, gib das WebSocket-Passwort ein und klicke auf „Quellen laden“. Wähle Quelle und Ausschnitt und klicke auf „Starten“. Das funktioniert mit lokalem OBS auf Port 4455. Die Brücke läuft bis „Stoppen“ oder bis zum Beenden des Servers. Pullticker speichert das Passwort nur für die Verbindung im Arbeitsspeicher.
3. Lege in OBS eine Browserquelle über das Video. Verwende `http://127.0.0.1:8767/overlay` und beispielsweise 1280 × 720 Pixel. Mit `/overlay?lang=de` oder `/overlay?lang=en` legst du die Sprache unabhängig vom OBS-Browser fest. Unter Linux muss das OBS-Paket die Browserquelle enthalten.

**Optional über das Terminal**

Für andere Ports, entfernte Rechner und Messungen kannst du die Brücke in einem zweiten Terminal starten. Nutze pro Quelle nur eine Brücke. Das Passwort wird verdeckt abgefragt. Für unbeaufsichtigten Betrieb gibt es die Umgebungsvariable `OBS_WEBSOCKET_PASSWORD`.

**Windows · PowerShell**

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --list
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --source "Kartenkamera" --crop opening
```

**Linux / WSL2**

```sh
.venv/bin/python -m pullticker.obs_bridge --list
.venv/bin/python -m pullticker.obs_bridge --source "Kartenkamera" --crop opening
```

`full` ist der Standard und passt das gesamte Bild ohne Verzerrung ein. `opening` und `burning` vergrößern bei 16:9 den Bereich links der Mitte. Für eigene Ausschnitte funktionieren in PowerShell und unter Linux vier Anteile des Bildes in der Reihenfolge links, oben, Breite, Höhe, z. B. `--crop 0.2,0,0.58,1`. Das JSON-Format bleibt möglich. Die Brücke nutzt standardmäßig 10 Bilder/s und Port 4455. Bei getrennten Rechnern oder WSL-Netzen muss die OBS-Adresse über `--obs-host` erreichbar sein. Den WebSocket nur in einem vertrauenswürdigen Netz betreiben. Mit `--player messung --frames 150` misst man den Weg vom Bildabruf bis zur Serverantwort in einer eigenen Sitzung. Bestätigung über mehrere Bilder und Zeichnen im Overlay kommen zeitlich hinzu.

Die Standard-Sitzung heißt `obs`. Für getrennte Openings denselben Namen bei `--player freitag`, `/?obs&player=freitag` und `/overlay?player=freitag` einsetzen. Pro Name nur eine aktive Bildquelle verwenden. Nach 1,5 Sekunden ohne Bilder erlischt die Kartenanzeige. Die Bilanz bleibt sichtbar. Das Overlay fragt alle 250 ms nach dem aktuellen Stand.

## Daten und Preise

Bilder werden lokal ausgewertet. Für die Preisabfrage gehen Kartenname, Set und Nummer bzw. Produkt-ID an den jeweiligen Dienst. Pullticker lädt Preise und Bestandszahlen im Hintergrund und speichert sie in `data/.cache/market.json`. Ein neuer Abruf ist nach sieben Tagen fällig. Ein älterer Verkauf bleibt pro Karte, Variante und Note gültig, bis ein neuerer Beleg eintrifft. Die Bilanz nutzt Cardmarket-Trends in Euro. Einzelverkäufe mit Originalwährung und PSA-Bestandszahlen stehen getrennt davon.

- [Prices by PokeInvest](https://www.pokeinvest.io/) · Der [MCP-Zugang](https://www.pokeinvest.io/pokemon-card-mcp-server) erlaubt ohne Schlüssel 300 Aufrufe pro Tag und Adresse. 60 bleiben für gerade bestätigte Hits reserviert. Hintergrundabfragen starten höchstens alle sechs Minuten. Hits kommen frühestens sieben Sekunden nach dem vorigen Aufruf dran. Offene Anfragen und Verbrauch bleiben bei Neustarts erhalten. Nur eindeutig zugeordnete englische Produkte werden übernommen. Die PSA-10-Rangliste umfasst nur Karten mit lokal vorliegenden PokeInvest-Werten.
- Die Quoten reichen bei einem großen Katalog nicht für einen wöchentlichen Vollabgleich. Auch bei vorhandenen Daten kann der Anbieter später aktualisieren. Bei laufendem Pullticker liefern `/market.json` den Status, `/prices.csv` alle Varianten und `/hits.csv` die Hits. Die Exporte sind für den eigenen Gebrauch. Anbieterbedingungen und Namensnennung beachten.
- [Cardmarket](https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json) liefert eine gemeinsame Preisdatei. `PULLTICKER_REFRESH=0 ./start.sh` (PowerShell vor dem Start `$env:PULLTICKER_REFRESH="0"`) unterbindet automatische Netzabrufe beim Start und im Betrieb. Die Einrichtung lädt separat die Kartendaten herunter.
- Mit `PULLTICKER_DAILY_LIMIT` und `PULLTICKER_HIT_RESERVE` lassen sich Abrufe und Reserve konfigurieren. `PULLTICKER_PRICE_TRANSPORT=rest` wechselt auf den [Einzelzugang](https://www.pokeinvest.io/data-api) mit bis zu 50 Abrufen ohne Schlüssel. Mit `POKEINVEST_API_KEY` ist REST voreingestellt. Das Tageslimit passend zum Tarif und dessen Monatsgrenzen setzen.
- `POKEINVEST_BULK_KEY` aktiviert anstelle der Einzelabfragen die kostenpflichtigen [CSV-Streams](https://www.pokeinvest.io/bulk-data). Deutsche Einzelverkäufe und PSA-Daten benötigen optional `PKMNPRICES_API_KEY` und `PULLTICKER_PKMN_LANGUAGES=DE` für [PkmnPrices](https://www.pkmnprices.com/docs/data-coverage). Das kann viele kostenpflichtige Abrufe auslösen. Diese Zugänge wurden mit Testantworten geprüft. Schlüssel nur als Umgebungsvariablen setzen.

## Speicherung und Grenzen

Pullticker speichert lokale Daten in `data/`. Wenn bereits Karten und Sitzungen in einem anderen Ordner liegen, setze `PULLTICKER_DATA` vor Setup und Start auf diesen Ordner. Dort entfällt das Präfix `data/` in den folgenden Pfaden.

Pulls, Variantenkorrekturen und Einkauf liegen in `data/sessions/openings.sqlite3`. Für ein Backup den Dienst anhalten und das gesamte Verzeichnis `data/sessions/` kopieren. „Neu starten“ leert die Pulls nach Bestätigung und behält die Kosten. Bei einem geänderten Katalog bleiben unbekannte Karten gespeichert. Die automatische Stapelzählung kann bei Rückblicken, identischen Karten oder mehreren Hits pro Pack abweichen. „+1“, „Entfernen“ und „Nachtragen“ korrigieren den Bestand. Bei einer Preisänderung bleibt der Hit-Status jedes erfassten Pulls erhalten. Der angezeigte Kartenwert folgt dem Preis.

Bei Nachdrucken prüft der erweiterte Katalog zuerst Setzeichen und Nummer. Ist der Aufdruck verdeckt, kann das beim Einkauf gespeicherte Set zwischen ähnlich guten Treffern mit demselben Motiv entscheiden. Dafür Set und Kosten eintragen und „Übernehmen“ drücken. Ohne Kaufpreis kann man 0 eingeben. Ohne Einkauf hilft bei Gleichstand die zuletzt gezeigte Folge von zwei verschiedenen, gezählten normalen Karten aus demselben Set und Stapel. Bei gemischten Sets oder unklaren Treffern die Karte erneut mit sichtbarer Nummer zeigen.

Für englische 151-Karten ist die automatische MEW-Folienentscheidung ohne eigene Kalibrierung deaktiviert. Vier eng ausgeschnittene, kontrastreiche Graustufenbilder des MEW-Aufdrucks aus eigenen Aufnahmen mit Seitenverhältnis ungefähr 32 zu 13 liefern die Vorlage. Je zwei normale und Reverse-Aufdrucke abwechselnd angeben und den Server neu starten.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.calibrate normal1.png reverse1.png normal2.png reverse2.png
```

```sh
.venv/bin/python -m scripts.calibrate normal1.png reverse1.png normal2.png reverse2.png
```

Die Vorlage bleibt in `data/calibration/mew.npy`. Burning Shadows nutzt separat diagonale Farbreflexe. Centering und Folienmessung können sich bei verdeckten Rändern oder Reflexen irren. Pullticker vergibt keine PSA-Note.

## Bekannte Einschränkungen

- Im ganzen Bild können kleine oder nur kurz sichtbare Karten fehlen. Wähle dann einen engeren Ausschnitt.
- Nachdrucke mit verdeckter Nummer lassen sich nicht immer unterscheiden. Fehlende Karten kannst du nachtragen.

## Sets auswählen

Beende den Server vor dem Erweitern und starte ihn danach wieder. Die folgenden Beispiele gelten für Windows. Unter Linux und WSL2 ersetzt du `.\setup.cmd` durch `./setup.sh`.

| Ziel | Befehl |
| --- | --- |
| Verfügbare Set-IDs mit Sprache und Kartenzahl anzeigen | `.\setup.cmd --list-sets` |
| 151 und Nacht in Flammen auf Deutsch hinzufügen | `.\setup.cmd --sets sv03.5-de sm3-de` |
| Alle verfügbaren deutschen Sets hinzufügen | `.\setup.cmd --sets de` |
| Alle verfügbaren deutschen und englischen Sets laden | `.\setup.cmd --full` |

Die Auswahl ergänzt vorhandene Sets. Die Setliste kommt von TCGdex. Nur Sets mit vollständigen Bildlinks sind auswählbar. Einzelne Downloads können trotzdem fehlen. Der volle Katalog umfasst rund 30.000 Karten und braucht etwa 4,5 GB zusätzlich. Vorhandene Bilder werden wiederverwendet, der Suchindex wird neu aufgebaut.

## Tests

`.\setup.cmd --test` oder `./setup.sh --test` installiert die Abhängigkeiten und prüft Python und JavaScript ohne private Daten oder externe Preisabfragen. Für den JavaScript-Test zusätzlich Node.js 22 installieren. `make check` prüft auch den Quellcode-Download. `make browser` testet einen laufenden Server mit Chrome und Playwright für Node.

## Projektaufbau

| Ordner | Aufgabe |
| --- | --- |
| `pullticker/` | Server, Bilderquellen, OBS-Brücke, Sitzungen und Bilanz |
| `pullticker/recognition/` | Kartensuche, Tracking, Folie und Randmessung |
| `pullticker/cards/` | Katalog, Referenzbilder und Suchindex |
| `pullticker/pricing/` | Datenanbieter, wöchentliche Aktualisierung und Exporte |
| `web/` | Overlay, Bedienseite und Testplayer |
| `scripts/` | Einrichtung, Kalibrierung und Wartung |
| `tests/` | Synthetische Testbilder, Python- und Browsertests |

Die HTTP-API akzeptiert ein vollständiges JPEG unter `POST /frame`. Sende `Content-Type: image/jpeg`, `X-Player` und `X-Video-Time` in Sekunden. `X-Crop` ist optional und verwendet ohne Angabe `full`. Die Antwort enthält `card` und `state.balance` mit Centbeträgen.

## Lizenz

Pullticker von [Muslix](https://github.com/Muslix) steht unter [AGPL-3.0-only](LICENSE) mit [Hinweisen nach Abschnitt 7 und NVIDIA-Erlaubnis](NOTICE). [Beiträge](CONTRIBUTING.md). Quellcode gibt es in der Bedienseite unter „Über“. Das Projekt ist unabhängig von Nintendo und The Pokémon Company. Die Lizenz gilt nur für den Code. Kartenbilder, auch die auf den Screenshots, sowie Marken, fremde Aufnahmen und Preisdaten gehören ihren jeweiligen Rechteinhabern.
