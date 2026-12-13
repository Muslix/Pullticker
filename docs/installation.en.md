# Install Pullticker on Windows

[Deutsch](installation.md) · [Back to the README](../README.en.md)

For the quick start you need 64-bit Windows 10 or 11, an internet connection and about 2 GB of free space. The full catalogue needs another 4.5 GB. Copy the commands into PowerShell one line at a time and press Enter.

## 1. Install uv

[uv](https://docs.astral.sh/uv/) is a small tool that downloads Python and every required package for you. Open “PowerShell” from the Start menu and run:

```powershell
winget install --id astral-sh.uv -e
```

Close the window afterwards. Only a new window knows the `uv` command.

## 2. Download Pullticker

1. On the GitHub page click **Code**, then **Download ZIP**.
2. Extract the ZIP, for example to `C:\Pullticker`.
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

Keep the window open. Open [the demo overlay](http://127.0.0.1:8767/overlay?demo=1) in your browser. The sample card confirms that the server and overlay are reachable. Press Ctrl + C to stop. Next time `.\start.cmd` is enough.

## 5. Try it with your own video

Open [Pullticker](http://127.0.0.1:8767) and select “English” at the top right if needed. Under “Local test”, select a video file and press play. The video stays on your computer. Start with English cards from 151 or Burning Shadows. For other cards, follow step 6 first.

![Local test with a recognized card, its price and the balance](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest-en.png)

## 6. Get cards and prices for your packs

The quick start recognizes 376 English cards from **151** and **Burning Shadows**. Stop Pullticker with Ctrl + C before expanding the catalogue. Choose the command for your packs.

| Task | PowerShell |
| --- | --- |
| List available sets | `.\setup.cmd --list-sets` |
| Add German 151 | `.\setup.cmd --sets sv03.5-de` |
| Add two German sets | `.\setup.cmd --sets sv03.5-de sm3-de` |
| Add every available German set | `.\setup.cmd --sets de` |

Use the following command for the full German and English catalogue.

```powershell
.\setup.cmd --full
```

This downloads about 30,000 cards from roughly 135 English and 80 German sets (as of December 2026) and needs about 4.5 GB of additional space. Setup took about ten minutes in a Windows test. The time depends on your computer and connection. Run `.\start.cmd` afterwards. The first start may display “Loading catalogue” for several minutes.

- **Which sets?** English cards from Base Set onwards, German cards from Black & White onwards.
- **New set released?** List the sets again and add it by ID. Pullticker reuses existing images and rebuilds the search index.
- **Set missing?** The data comes from [TCGdex](https://tcgdex.dev/). Pullticker cannot recognize sets without images there. This mainly affects promo cards and some special sets.

**Prices:** There is nothing to set up. Pullticker downloads the Cardmarket price list on startup and renews it about once a week. You need no account or key. The price is the Cardmarket trend of the card in euros. It does not consider the language or condition of your copy. For English cards, individual sales and PSA values from PokeInvest are added over time.

Enter the purchase in the section where you show the cards and click “Apply”. Local test, YouTube & Twitch and OBS keep separate balances. See the [README](../README.en.md#market-data) for details.

## 7. Connect OBS

**In OBS**

1. Open Tools → **WebSocket Server Settings**. Enable the WebSocket server and authentication.
2. Choose “Show Connect Info” and copy the server password.

**In Pullticker**

1. Open [the OBS page](http://127.0.0.1:8767/?obs) and expand “Connect to OBS”.
2. Enter the WebSocket password and click “Load sources”. OBS must run on the same computer on the default port 4455.
3. Choose your camera or media source without the overlay. Start with “Full frame” and click “Start”. Hold a card close to the camera. For a tighter crop left of centre, choose “Opening”. “Burning” sits slightly further right.
4. Click “Stop” to disconnect. Closing the page keeps the bridge running. For other ports and computers, use the [command line](../README.en.md#connect-obs).

**Show the overlay**

1. Add a **Browser** source above the video in your scene.
2. Set the URL to `http://127.0.0.1:8767/overlay`, width 1280, height 720.
3. Enter the purchase on the OBS page and click “Apply”. Use `http://127.0.0.1:8767/overlay?lang=en` to force English in the overlay.

![Overlay on a sample video](https://github.com/Muslix/Pullticker/releases/download/bilder/overlay-en.png)

<sub>Card artwork: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker is an independent project.</sub>

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Pullticker asks for uv | Follow step 1 and open a new PowerShell window. |
| An error appears at startup | The window stays open on errors. Check the last message and run setup again if packages are missing. |

| The page does not load | Addresses with `127.0.0.1` only work on the computer running Pullticker. The window running `.\start.cmd` must stay open. |
| No card is recognized | Does the card belong to an installed set (step 6)? Is it large and sharp inside the analyzed area? |
| The connection is refused | Start OBS and enable the WebSocket server. |

## Update and remove

Your pulls and cards are stored in the `data` subfolder. For a new version stop Pullticker, extract the new ZIP into a new folder, copy `data` over and run `.\setup.cmd` there.

To remove Pullticker delete the folder. Remove uv with `winget uninstall --id astral-sh.uv -e`.
