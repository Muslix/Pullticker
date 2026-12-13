# Pullticker unter Windows installieren

[English](installation.en.md) · [Zurück zur README](../README.md)

Für den Schnellstart brauchst du Windows 10 oder 11 (64 Bit), Internet und etwa 2 GB freien Speicher. Der volle Katalog braucht zusätzlich rund 4,5 GB. Kopiere die Befehle einzeln in die PowerShell und bestätige mit Enter.

## 1. uv installieren

[uv](https://docs.astral.sh/uv/) ist ein kleines Hilfsprogramm, das Python und alle benötigten Pakete für dich lädt. Öffne im Startmenü „PowerShell“ und gib ein:

```powershell
winget install --id astral-sh.uv -e
```

Schließe das Fenster danach. Erst ein neues Fenster kennt den Befehl `uv`.

## 2. Pullticker herunterladen

1. Auf der GitHub-Seite auf **Code** und dann auf **Download ZIP** klicken.
2. Die ZIP entpacken, z. B. nach `C:\Pullticker`.
3. Den Ordner öffnen, in dem `setup.cmd` liegt.
4. Oben in die Adresszeile des Explorers klicken, `powershell` eintippen und Enter drücken. Das Fenster ist jetzt im richtigen Ordner.

## 3. Einrichten

```powershell
.\setup.cmd
```

Das dauert je nach Internet einige Minuten. Mit NVIDIA-Grafikkarte lädt das Setup zusätzliche Pakete, der Ordner wird dann rund 1,3 GB groß. Ohne NVIDIA-Karte rechnet der Prozessor. Bricht der Download ab, denselben Befehl noch einmal starten.

## 4. Starten

```powershell
.\start.cmd
```

Lass das Fenster offen. Öffne [das Beispiel-Overlay](http://127.0.0.1:8767/overlay?demo=1) im Browser. Wenn die Beispielkarte erscheint, sind Server und Overlay erreichbar. Mit Strg + C beendest du Pullticker. Beim nächsten Mal genügt `.\start.cmd`.

## 5. Mit einem eigenen Video ausprobieren

Öffne [Pullticker](http://127.0.0.1:8767) und wähle oben rechts bei Bedarf „Deutsch“. Wähle im „Lokalen Test“ eine Videodatei und drücke auf Wiedergabe. Das Video bleibt auf deinem Rechner. Für den ersten Test funktionieren englische Karten aus 151 oder Burning Shadows. Für andere Karten folge zuerst Schritt 6.

![Aufnahmetest mit erkannter Karte, Preis und Bilanz](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest.png)

## 6. Karten und Preise für deine Packs laden

Nach dem Schnellstart erkennt Pullticker 376 englische Karten aus **151** und **Burning Shadows**. Beende Pullticker vor dem Erweitern mit Strg + C. Wähle dann den passenden Befehl.

| Ziel | PowerShell |
| --- | --- |
| Verfügbare Sets anzeigen | `.\setup.cmd --list-sets` |
| Deutsches 151 hinzufügen | `.\setup.cmd --sets sv03.5-de` |
| Zwei deutsche Sets hinzufügen | `.\setup.cmd --sets sv03.5-de sm3-de` |
| Alle verfügbaren deutschen Sets hinzufügen | `.\setup.cmd --sets de` |

Für den ganzen Katalog mit deutschen und englischen Karten verwende diesen Befehl.

```powershell
.\setup.cmd --full
```

Das lädt rund 30.000 Karten aus etwa 135 englischen und 80 deutschen Sets (Stand Dezember 2026). Plane dafür etwa 4,5 GB zusätzlichen Speicherplatz ein. Im Windows-Test dauerte das Einrichten rund zehn Minuten. Die Zeit hängt von Rechner und Verbindung ab. Starte Pullticker danach mit `.\start.cmd`. Beim ersten Start kann „Katalog wird geladen“ einige Minuten stehen bleiben.

- **Welche Sets?** Englische Karten ab dem Grundset, deutsche ab Schwarz & Weiß.
- **Neues Set erschienen?** Zeige die Setliste erneut an und füge das Set mit seiner ID hinzu. Vorhandene Bilder bleiben erhalten. Pullticker baut den Suchindex neu auf.
- **Set fehlt?** Die Daten kommen von [TCGdex](https://tcgdex.dev/). Sets, für die dort Bilder fehlen, kann Pullticker nicht erkennen. Das betrifft vor allem Promokarten und einige Sondersets.

**Preise:** Dafür musst du nichts einrichten. Pullticker lädt beim Start die Preisliste von Cardmarket und erneuert sie etwa einmal pro Woche. Ein Konto oder Schlüssel ist nicht nötig. Der Preis ist der Cardmarket-Trend der Karte. Sprache und Zustand deiner Karte berücksichtigt er nicht. Für englische Karten kommen nach und nach Einzelverkäufe und PSA-Werte von PokeInvest dazu.

Trage deinen Einkauf in dem Bereich ein, in dem du die Karten zeigst, und klicke auf „Übernehmen“. Lokaler Test, YouTube & Twitch und OBS führen getrennte Bilanzen. Mehr dazu steht in der [README](../README.md#daten-und-preise).

## 7. Mit OBS verbinden

**In OBS**

1. Werkzeuge → **WebSocket-Servereinstellungen** öffnen. „WebSocket-Server aktivieren“ und „Authentifizierung aktivieren“ einschalten.
2. Über „Verbindungsinformationen anzeigen“ das Serverpasswort kopieren.

**In Pullticker**

1. Öffne [die OBS-Seite](http://127.0.0.1:8767/?obs) und klappe „OBS verbinden“ auf.
2. Gib das WebSocket-Passwort ein und klicke auf „Quellen laden“. OBS muss auf demselben Rechner mit dem Standardport 4455 laufen.
3. Wähle die Kamera oder Medienquelle ohne Overlay. Beginne mit „Ganzes Bild“ und klicke auf „Starten“. Halte eine Karte groß ins Bild. Für einen engeren Ausschnitt links der Mitte kannst du „Opening“ wählen. „Burning“ liegt etwas weiter rechts.
4. Zum Beenden klicke auf „Stoppen“. Beim Schließen der Seite läuft die Erkennung weiter. Für andere Ports und Rechner gibt es die [Kommandozeile](../README.md#obs-verbinden).

**Overlay einblenden**

1. In der Szene unter „Quellen“ eine **Browserquelle** über dem Video hinzufügen.
2. Als Adresse `http://127.0.0.1:8767/overlay` eintragen, Breite 1280, Höhe 720.
3. Trage den Einkauf auf der OBS-Seite ein und klicke auf „Übernehmen“. Mit `http://127.0.0.1:8767/overlay?lang=de` kannst du Deutsch im Overlay fest vorgeben.

![Overlay über einem Beispielvideo](https://github.com/Muslix/Pullticker/releases/download/bilder/overlay.png)

<sub>Kartenmotive: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker ist ein unabhängiges Projekt.</sub>

## Wenn etwas nicht klappt

| Problem | Lösung |
| --- | --- |
| Pullticker fordert uv an | Schritt 1 ausführen und ein neues PowerShell-Fenster öffnen. |
| Beim Start erscheint eine Fehlermeldung | Das Fenster bleibt bei Fehlern offen. Prüfe die letzte Meldung und führe bei fehlenden Paketen das Setup erneut aus. |

| Die Seite lädt nicht | Die Adressen mit `127.0.0.1` gelten nur auf dem Rechner, auf dem Pullticker läuft. Das Fenster mit `.\start.cmd` muss geöffnet sein. |
| Keine Karte wird erkannt | Gehört die Karte zu einem geladenen Set (Schritt 6)? Liegt sie groß und scharf im ausgewerteten Bereich? |
| `Es konnte keine Verbindung hergestellt werden` | OBS starten und den WebSocket-Server aktivieren. |

## Aktualisieren und entfernen

Deine Pulls und Karten liegen im Unterordner `data`. Für eine neue Version Pullticker beenden, die neue ZIP in einen neuen Ordner entpacken, `data` hinüberkopieren und dort `.\setup.cmd` ausführen.

Zum Entfernen den Ordner löschen. uv entfernst du mit `winget uninstall --id astral-sh.uv -e`.
