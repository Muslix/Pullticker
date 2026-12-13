# Install Pullticker on Windows

[Deutsch](installation.md) · [Back to the README](../README.en.md)

You need 64-bit Windows 10 or 11, an internet connection and about 2 GB of free space. No programming is required. Copy the commands into PowerShell one line at a time and press Enter. The Pullticker interface is in German.

## 1. Install uv

[uv](https://docs.astral.sh/uv/) is a small tool that downloads Python and every required package for you. Open “PowerShell” from the Start menu and run:

```powershell
winget install --id astral-sh.uv -e
```

Close the window afterwards. Only a new window knows the `uv` command.

## 2. Download Pullticker

1. On the GitHub page click **Code**, then **Download ZIP**.
2. Extract the ZIP, for example to `C:\Pullticker`. For now the path must **not contain accents or other special characters**. If your user folder is called `Jürgen`, avoid Downloads and Documents.
3. Open the folder that contains `setup.cmd`.
4. Click the address bar in Explorer, type `powershell` and press Enter. The window now points to the right folder.

## 3. Set up

```powershell
.\setup.cmd
```

This takes a few minutes depending on your connection. With an NVIDIA graphics card setup downloads extra packages and the folder grows to about 1.3 GB. Without one the processor does the work. If a download fails, run the same command again.

## 4. Start

```powershell
.\start.cmd
```

Keep the window open while you use Pullticker. Then open the [overlay demo](http://127.0.0.1:8767/overlay?demo=1) in your browser. If you see the sample card, everything works. Press Ctrl + C to stop. Next time `.\start.cmd` is enough.

## 5. Try it with your own video

Open the [local test](http://127.0.0.1:8767/), choose a video file and press play. The video stays on your computer.

![Local test with a recognized card, its price and the balance](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest.png)

After setup Pullticker only knows the **English** cards from 151 and Burning Shadows. This command adds more German and English sets. It needs several gigabytes and a lot of time:

```powershell
.\setup.cmd --full
```

## 6. Connect OBS

**In OBS**

1. Open Tools → **WebSocket Server Settings**. Enable the WebSocket server and authentication.
2. Choose “Show Connect Info” and copy the server password.

**In a second PowerShell window** (open it as in step 2 and keep Pullticker running in the first one)

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --list
```

Enter the password to see the names of your sources. Then use the name of your card camera:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --source "Card Camera" --crop opening
```

In a 16:9 picture `opening` covers the area left of the center and `burning` sits slightly further right. Hold the cards large inside that area.

**Show the overlay**

1. Add a **Browser** source above the video in your scene.
2. Set the URL to `http://127.0.0.1:8767/overlay`, width 1280, height 720.
3. Enter the purchase on the [OBS control page](http://127.0.0.1:8767/?obs) and click “Übernehmen”.

![Overlay on a sample video](https://github.com/Muslix/Pullticker/releases/download/bilder/overlay.png)

<sub>Card artwork: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker is an independent project.</sub>

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Windows cannot find the command `py` | uv is missing or the window is still the old one. Repeat step 1 and open a new window. |
| The window closes immediately | Start `setup.cmd` and `start.cmd` from PowerShell instead of double-clicking them, so the message stays visible. |
| Pullticker crashes on startup | Does the path contain an accent? Move the folder to `C:\Pullticker`, delete its `.venv` subfolder and run `.\setup.cmd` again. |
| The page does not load | The window running `.\start.cmd` must stay open. |
| No card is recognized | Does the card belong to an installed set? Is it large and sharp inside the analyzed area? |
| The connection is refused | Start OBS and enable the WebSocket server. |

## Update and remove

Your pulls and cards are stored in the `data` subfolder. For a new version stop Pullticker, extract the new ZIP into a new folder, copy `data` over and run `.\setup.cmd` there.

To remove Pullticker delete the folder. Remove uv with `winget uninstall --id astral-sh.uv -e`.
