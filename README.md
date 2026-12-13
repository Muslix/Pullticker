# Pullticker

[English](README.en.md) · [Lizenz](LICENSE) · [Hinweise](NOTICE) · [Kommerzielle Lizenz](COMMERCIAL.md)

Pullticker erkennt Pokémon-Sammelkarten aus einer OBS-Quelle oder einer eigenen Aufnahme. Python bestätigt Treffer über mehrere Bilder, zählt Pulls und rechnet den Einkauf gegen den geschätzten Kartenwert. Das transparente Overlay zeigt die aktuelle Karte und die Bilanz. Die Beispielkarte und Beträge im Bild sind erfunden.

![Pullticker als Browserquelle in OBS mit der Beispielkarte Polarlicht](docs/overlay.png)

## Schnellstart für Linux und WSL2

Unterstützt werden Linux x86-64 und WSL2 mit [uv](https://docs.astral.sh/uv/) oder Python 3.13 mit venv und pip. Für natives Windows gibt es noch keinen Installer. Nach dem Entpacken im Projektordner ausführen.

```sh
./setup.sh
./start.sh
```

Der erste Befehl legt eine virtuelle Umgebung an und lädt die englischen Referenzen für 151 und Burning Shadows von [TCGdex](https://tcgdex.dev/). Bei einer Unterbrechung denselben Befehl wiederholen. Danach genügt `./start.sh`. Pullticker lauscht nur lokal auf Port 8767. Der Server startet mit CPU-Unterstützung.

- [Overlay-Demo](http://127.0.0.1:8767/overlay?demo=1) zeigt die Gestaltung sofort.
- [Aufnahmetest](http://127.0.0.1:8767/) öffnet eigene Videos lokal. Unter „Bildquelle und Overlay“ den Ausschnitt anpassen. Eine einzelne, möglichst große Karte in einem annähernd quadratischen Bereich funktioniert am besten.
- [YouTube und Twitch testen](http://127.0.0.1:8767/?links) öffnet den offiziellen Player in einem eigenen Tab. Nur Inhalte verwenden, die du nutzen darfst. Video starten, zu Pullticker zurückkehren, „Tab freigeben“ anklicken und den Videotab auswählen. Dafür eignet sich z. B. Chrome am Desktop. Falls Einbetten gesperrt ist, führt „Beim Anbieter öffnen“ zur Originalseite. Geschützte Inhalte können schwarz bleiben. Die Freigabe gilt nur für den gewählten Tab, ohne Ton oder gespeicherte Aufnahme. Der Browser kontaktiert den Anbieter. Der Link wird über das URL-Fragment an den Videotab übergeben und nicht an den lokalen Server gesendet. „Freigabe beenden“ stoppt die Analyse. Vor einem neuen Opening die separate Testsitzung `links` zurücksetzen.
- [OBS-Bedienseite](http://127.0.0.1:8767/?obs) dient der Eingabe von Kosten, Mengen und Korrekturen. Der Server arbeitet auch bei geschlossenem Testplayer.

## OBS verbinden

1. In OBS unter Werkzeuge den [WebSocket-Server](https://obsproject.com/kb/remote-control-guide) mit Passwort aktivieren. In OBS eine einzelne Kamera oder Medienquelle ohne Overlay als Eingang verwenden.
2. In einem zweiten Terminal die Quellennamen abfragen und die richtige Quelle einsetzen. Das Passwort wird verdeckt abgefragt. Für unbeaufsichtigten Betrieb gibt es die Umgebungsvariable `OBS_WEBSOCKET_PASSWORD`.
3. In der Szene eine Browserquelle über das Video legen. Die feste URL lautet `http://127.0.0.1:8767/overlay`. Als Größe z. B. 1280 × 720 wählen. Bei einer Linux-Installation ohne Browserquelle ist ein OBS-Paket mit obs-browser erforderlich.

```sh
.venv/bin/python obs_bridge.py --list
.venv/bin/python obs_bridge.py --source "Kartenkamera" --crop full
```

Für einen eigenen Ausschnitt z. B. `--crop '{"x":0.2,"y":0,"width":0.58,"height":1}'` verwenden. Die Werte sind Anteile des Bildes. Die Brücke nutzt standardmäßig 10 Bilder/s und Port 4455. Bei getrennten Rechnern oder WSL-Netzen muss die OBS-Adresse über `--obs-host` erreichbar sein. Den WebSocket nur in einem vertrauenswürdigen Netz betreiben. Mit `--player messung --frames 150` misst man den Weg vom Bildabruf bis zur Serverantwort in einer eigenen Sitzung. Bestätigung über mehrere Bilder und Zeichnen im Overlay kommen zeitlich hinzu.

Die Standard-Sitzung heißt `obs`. Für getrennte Openings denselben Namen bei `--player freitag`, `/?obs&player=freitag` und `/overlay?player=freitag` einsetzen. Pro Name nur eine aktive Bildquelle verwenden. Nach 1,5 Sekunden ohne Bilder erlischt die Kartenanzeige. Die Bilanz bleibt sichtbar. Das Overlay fragt alle 250 ms nach dem aktuellen Stand.

## Daten und Preise

Bilder werden lokal ausgewertet. Für die Preisabfrage gehen Kartenname, Set und Nummer bzw. Produkt-ID an den jeweiligen Dienst. Pullticker lädt Preise und Bestandszahlen im Hintergrund und speichert sie in `.cache/market.json`. Ein neuer Abruf ist nach sieben Tagen fällig. Ein älterer Verkauf bleibt pro Karte, Variante und Note gültig, bis ein neuerer Beleg eintrifft. Die Bilanz nutzt Cardmarket-Trends in Euro. Einzelverkäufe mit Originalwährung und PSA-Bestandszahlen stehen getrennt davon.

- [Prices by PokeInvest](https://www.pokeinvest.io/) · Der [MCP-Zugang](https://www.pokeinvest.io/pokemon-card-mcp-server) erlaubt ohne Schlüssel 300 Aufrufe pro Tag und Adresse. 60 bleiben für gerade bestätigte Hits reserviert. Hintergrundabfragen starten höchstens alle sechs Minuten. Hits kommen frühestens sieben Sekunden nach dem vorigen Aufruf dran. Offene Anfragen und Verbrauch bleiben bei Neustarts erhalten. Nur eindeutig zugeordnete englische Produkte werden übernommen.
- Die Quoten reichen bei einem großen Katalog nicht für einen wöchentlichen Vollabgleich. Auch bei vorhandenen Daten kann der Anbieter später aktualisieren. [Status](http://127.0.0.1:8767/market.json) · [Alle Varianten](http://127.0.0.1:8767/prices.csv) · [Hits](http://127.0.0.1:8767/hits.csv). Die Exporte sind für den eigenen Gebrauch. Anbieterbedingungen und Namensnennung beachten.
- [Cardmarket](https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json) liefert eine gemeinsame Preisdatei. `PULLTICKER_REFRESH=0 ./start.sh` unterbindet automatische Netzabrufe beim Start und im Betrieb. Die Einrichtung lädt separat die Kartendaten herunter.
- Mit `PULLTICKER_DAILY_LIMIT` und `PULLTICKER_HIT_RESERVE` lassen sich Abrufe und Reserve konfigurieren. `PULLTICKER_PRICE_TRANSPORT=rest` wechselt auf den [Einzelzugang](https://www.pokeinvest.io/data-api) mit bis zu 50 Abrufen ohne Schlüssel. Mit `POKEINVEST_API_KEY` ist REST voreingestellt. Das Tageslimit passend zum Tarif und dessen Monatsgrenzen setzen.
- `POKEINVEST_BULK_KEY` aktiviert anstelle der Einzelabfragen die kostenpflichtigen [CSV-Streams](https://www.pokeinvest.io/bulk-data). Deutsche Einzelverkäufe und PSA-Daten benötigen optional `PKMNPRICES_API_KEY` und `PULLTICKER_PKMN_LANGUAGES=DE` für [PkmnPrices](https://www.pkmnprices.com/docs/data-coverage). Das kann viele kostenpflichtige Abrufe auslösen. Diese Zugänge wurden mit Testantworten geprüft. Schlüssel nur als Umgebungsvariablen setzen.

## Speicherung und Grenzen

Pulls, Variantenkorrekturen und Einkauf liegen in `sessions/openings.sqlite3`. Für ein Backup den Dienst anhalten und das gesamte Verzeichnis `sessions/` kopieren. „Neu starten“ leert die Pulls nach Bestätigung und behält die Kosten. Bei einem geänderten Katalog bleiben unbekannte Karten gespeichert. Die automatische Stapelzählung kann bei Rückblicken, identischen Karten oder mehreren Hits pro Pack abweichen. „+1“, „Entfernen“ und „Nachtragen“ korrigieren den Bestand.

Für englische 151-Karten ist die automatische MEW-Folienentscheidung ohne eigene Kalibrierung deaktiviert. Vier eng ausgeschnittene, kontrastreiche Graustufenbilder des MEW-Aufdrucks aus eigenen Aufnahmen mit Seitenverhältnis ungefähr 32 zu 13 liefern die Vorlage. Je zwei normale und Reverse-Aufdrucke abwechselnd angeben und den Server neu starten.

```sh
.venv/bin/python calibrate.py normal1.png reverse1.png normal2.png reverse2.png
```

Die Vorlage bleibt in `calibration/mew.npy`. Burning Shadows nutzt separat diagonale Farbreflexe. Centering und Folienmessung können sich bei verdeckten Rändern oder Reflexen irren. Pullticker vergibt keine PSA-Note.

## Erweiterung und Tests

`./setup.sh --full` erweitert den Index auf verfügbare deutsche und englische Sets. Dabei werden viele tausend Bilder geladen. Viel Speicherplatz und Zeit einplanen. Die optionale GPU-Suche benötigt einen vollständigen Index, die Pakete in `requirements-gpu.txt` und `bash build_gpu.sh`. Die lokale Baukonfiguration zielt auf CUDA 12, g++-13 und sm_89. Bei Bedarf die Architektur im Skript anpassen.

`./setup.sh --test` installiert die Abhängigkeiten und prüft ohne private Daten oder externe Preisabfragen die Python- und JavaScript-Funktionen. Zusätzlich Node.js 22 verwenden. `make check` prüft auch den Quellcode-Download. `make browser` testet einen laufenden Server mit Chrome und Playwright für Node. Das HTTP-API akzeptiert ein vollständiges JPEG unter `POST /frame` mit `X-Player`, `X-Video-Time` in Sekunden und `X-Crop`. Die Antwort enthält `card` und `state.balance` mit Centbeträgen.

## Lizenz

Pullticker von [Muslix](https://github.com/Muslix) steht unter [AGPL-3.0-only](LICENSE) mit [Hinweisen nach Abschnitt 7 und NVIDIA-Erlaubnis](NOTICE). [Beiträge](CONTRIBUTING.md) · [Kommerzielle Lizenz](COMMERCIAL.md). Quellcode gibt es in der Bedienseite unter „Über“. Das Projekt ist unabhängig von Nintendo und The Pokémon Company. Die Lizenz erfasst keine fremden Kartenbilder, Marken, Aufnahmen oder Preisbestände. Die Demo zeigt ausschließlich synthetische Daten.
