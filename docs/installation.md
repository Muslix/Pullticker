# Pullticker unter Windows installieren

[English](installation.en.md) · [Zurück zur README](../README.md)

Du brauchst Windows 10 oder 11 (64 Bit), Internet und etwa 2 GB freien Speicher. Programmieren musst du nicht. Die Befehle kopierst du Zeile für Zeile in die PowerShell und bestätigst mit Enter.

## 1. uv installieren

[uv](https://docs.astral.sh/uv/) ist ein kleines Hilfsprogramm, das Python und alle benötigten Pakete für dich lädt. Öffne im Startmenü „PowerShell“ und gib ein:

```powershell
winget install --id astral-sh.uv -e
```

Schließe das Fenster danach. Erst ein neues Fenster kennt den Befehl `uv`.

## 2. Pullticker herunterladen

1. Auf der GitHub-Seite auf **Code** und dann auf **Download ZIP** klicken.
2. Die ZIP entpacken, z. B. nach `C:\Pullticker`. Der Pfad darf derzeit **keine Umlaute oder Sonderzeichen** enthalten. Heißt dein Benutzerordner z. B. `Jürgen`, nimm nicht „Downloads“ oder „Dokumente“.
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

Das Fenster offen lassen, solange du Pullticker nutzt. Öffne danach im Browser die [Overlay-Demo](http://127.0.0.1:8767/overlay?demo=1). Siehst du die Beispielkarte, läuft alles. Mit Strg + C beendest du Pullticker. Beim nächsten Mal genügt `.\start.cmd`.

## 5. Mit einem eigenen Video ausprobieren

Öffne den [Aufnahmetest](http://127.0.0.1:8767/), wähle eine Videodatei und drücke auf Wiedergabe. Das Video bleibt auf deinem Rechner.

![Aufnahmetest mit erkannter Karte, Preis und Bilanz](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest.png)

Nach dem Setup kennt Pullticker nur die **englischen** Karten aus 151 und Burning Shadows. Weitere deutsche und englische Sets lädt dieser Befehl. Er braucht mehrere Gigabyte und viel Zeit:

```powershell
.\setup.cmd --full
```

## 6. Mit OBS verbinden

**In OBS**

1. Werkzeuge → **WebSocket-Servereinstellungen** öffnen. „WebSocket-Server aktivieren“ und „Authentifizierung aktivieren“ einschalten.
2. Über „Verbindungsinformationen anzeigen“ das Serverpasswort kopieren.

**In einem zweiten PowerShell-Fenster** (wie in Schritt 2 öffnen, Pullticker läuft im ersten weiter)

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --list
```

Nach dem Passwort erscheinen die Namen deiner Quellen. Setze den Namen deiner Kartenkamera ein:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --source "Kartenkamera" --crop opening
```

`opening` wertet bei einem Bild im Format 16:9 den Bereich links der Mitte aus, `burning` liegt etwas weiter rechts. Halte die Karten groß in diesen Bereich.

**Overlay einblenden**

1. In der Szene unter „Quellen“ eine **Browserquelle** über dem Video hinzufügen.
2. Als Adresse `http://127.0.0.1:8767/overlay` eintragen, Breite 1280, Höhe 720.
3. Kaufpreis und Produkt auf der [OBS-Bedienseite](http://127.0.0.1:8767/?obs) eintragen und „Übernehmen“ drücken.

![Overlay über einem Beispielvideo](https://github.com/Muslix/Pullticker/releases/download/bilder/overlay.png)

<sub>Kartenmotive: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker ist ein unabhängiges Projekt.</sub>

## Wenn etwas nicht klappt

| Problem | Lösung |
| --- | --- |
| `Der Befehl "py" ist entweder falsch geschrieben …` | uv fehlt oder das Fenster ist noch das alte. Schritt 1 ausführen und ein neues Fenster öffnen. |
| Das Fenster schließt sich sofort | `setup.cmd` und `start.cmd` nicht doppelklicken, sondern in der PowerShell starten. Dann bleibt die Meldung stehen. |
| Pullticker stürzt beim Start ab | Liegt der Ordner in einem Pfad mit Umlaut? Nach `C:\Pullticker` verschieben, den Unterordner `.venv` löschen und `.\setup.cmd` erneut ausführen. |
| Die Seite lädt nicht | Das Fenster mit `.\start.cmd` muss geöffnet sein. |
| Keine Karte wird erkannt | Gehört die Karte zu einem geladenen Set? Liegt sie groß und scharf im ausgewerteten Bereich? |
| `Es konnte keine Verbindung hergestellt werden` | OBS starten und den WebSocket-Server aktivieren. |

## Aktualisieren und entfernen

Deine Pulls und Karten liegen im Unterordner `data`. Für eine neue Version Pullticker beenden, die neue ZIP in einen neuen Ordner entpacken, `data` hinüberkopieren und dort `.\setup.cmd` ausführen.

Zum Entfernen den Ordner löschen. uv entfernst du mit `winget uninstall --id astral-sh.uv -e`.
