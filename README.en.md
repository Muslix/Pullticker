# Pullticker

[Deutsch](README.md) · [Windows guide](docs/installation.en.md) · [Quick start](#quick-start) · [Connect OBS](#connect-obs) · [License](LICENSE) · [Notice](NOTICE)

Pullticker recognizes Pokémon trading cards in an OBS source or a recording. The Python service confirms matches across frames, counts pulls and compares the estimated card value with the purchase cost. A transparent overlay shows the current card and the running balance.

![Screenshot of the test page: Pikachu is recognized and outlined next to its price, the hit and the balance](https://github.com/Muslix/Pullticker/releases/download/bilder/aufnahmetest.png)

**Overlay on the video**

![The overlay tracks cards, value and balance during the opening](https://github.com/Muslix/Pullticker/releases/download/bilder/opening.gif)

**Control page with the counted pulls**

![Screenshot of the OBS control page with purchase, balance and latest pulls](https://github.com/Muslix/Pullticker/releases/download/bilder/bedienseite.png)

<sub>Screenshots of the running app. The screenshots show the German interface. The video is staged, recognition and prices are real (Cardmarket trend of 12 December 2026). Card artwork: ©2023 Pokémon / Nintendo / Creatures / GAME FREAK. Pullticker is an independent project, neither affiliated with nor endorsed by these companies.</sub>

## Quick start

**New here? The [Windows guide](docs/installation.en.md) walks you through every step up to the finished OBS overlay and explains how to get cards and prices for your packs.**

Use Windows x64, x86-64 Linux or WSL2. Install [uv](https://docs.astral.sh/uv/) or Python 3.13 with venv and pip. On Windows the Python option requires the `py` launcher. Extract the archive and open a terminal in the project directory.

**Windows · PowerShell**

```powershell
.\setup.cmd
.\start.cmd
```

**Linux and WSL2**

```sh
./setup.sh
./start.sh
```

Setup creates a virtual environment and downloads 376 English cards from **151** and **Burning Shadows** via [TCGdex](https://tcgdex.dev/). Run setup again to resume an interrupted installation. On subsequent starts run just the start command.

**Other sets or German cards?** Stop Pullticker with Ctrl + C. Add German 151 with `.\setup.cmd --sets sv03.5-de` on Windows or `./setup.sh --sets sv03.5-de` on Linux and WSL2. [Choose more sets](#choose-sets).

Open [Pullticker](http://127.0.0.1:8767) in a browser on the same computer. The interface follows the browser language. Switch between German and English at the top right. This reloads the page, so choose the language before starting playback.

**Each source has its own balance.** Select the source, enter the purchase there and click “Apply”.

- **Local test** opens your recording in the browser. Adjust the crop around one large, clearly visible card. A roughly square region works best. The first file uses the prepared session. Further files get their own ledger and overlay URL. Reopening the same file restores its pulls. The browser computes an identifier from the file name, size, modification time and samples of the first and last bytes. The file name stays in the browser.
- **YouTube & Twitch** uses the official players. Only share content you have permission to use. If “Play here” is available, share the current Pullticker tab and keep the player visible. Only the player is analysed. Alternatively, click “Open video” to launch a second tab. Start playback, return to Pullticker, click “Share tab” and select the video tab. If embedding is unavailable, try “Open on provider site”. Protected content may appear black. Your browser contacts the provider. Analysis receives neither audio nor the video URL and saves no recording. Click “Stop sharing” when done. Reset the separate `links` session before a new opening.
- **OBS** connects your card camera and shows the results. The server continues working with the browser closed.

Preview the overlay with sample data at `http://127.0.0.1:8767/overlay?demo=1`.

## GPU and CPU

Setup installs optional CUDA support when it detects an NVIDIA GPU. Pullticker prefers GPU search for all inputs and both catalogue sizes. It tests the search on startup. Linux and WSL2 can also run feature extraction on CV-CUDA. Native Windows uses OpenCV on the CPU for that step. If a GPU step fails, it retries on the CPU. Restart to probe the GPU again.

The compute status at `http://127.0.0.1:8767/compute.json` reports feature extraction (`features`) and card search (`search`) separately. To use only the CPU, set `$env:PULLTICKER_GPU="0"` in PowerShell or `export PULLTICKER_GPU=0` in the shell before setup and startup.

## Connect OBS

1. Enable the password-protected [WebSocket server](https://obsproject.com/kb/remote-control-guide) under Tools. Use a single camera or media input without the overlay.
2. Open [Connect to OBS](http://127.0.0.1:8767/?obs), enter the WebSocket password and click “Load sources”. Choose a source and crop and click “Start”. This uses local OBS on port 4455. The bridge keeps running until you click “Stop” or shut down the server. Pullticker keeps the password in memory only for the connection.
3. Place a browser source above the video in OBS. Set its URL to `http://127.0.0.1:8767/overlay` and use a size such as 1280 × 720. Use `/overlay?lang=en` or `/overlay?lang=de` to override the OBS browser language. Linux requires an OBS package with the browser source.

**Optional command line**

For other ports, remote hosts and measurements, start the bridge in a second terminal. Use one bridge per source. The password prompt hides input. Set `OBS_WEBSOCKET_PASSWORD` for unattended use.

**Windows · PowerShell**

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --list
.\.venv\Scripts\python.exe -X utf8 -m pullticker.obs_bridge --source "Card Camera" --crop opening
```

**Linux / WSL2**

```sh
.venv/bin/python -m pullticker.obs_bridge --list
.venv/bin/python -m pullticker.obs_bridge --source "Card Camera" --crop opening
```

The default `full` fits the full frame without stretching it. `opening` and `burning` enlarge a region left of centre in a 16:9 video. For a custom crop use fractions of the frame in the order left, top, width, height. For example, `--crop 0.2,0,0.58,1` works in PowerShell and on Linux. JSON is also supported. The bridge defaults to 10 frames/s and port 4455. Use `--obs-host` to reach OBS on a separate computer or WSL network. Only use WebSocket on a trusted network. Add `--player benchmark --frames 150` to measure the time from frame request to server response in a separate session. Confirmation and overlay rendering take additional time.

The default session is `obs`. Use matching names such as `--player friday`, `/?obs&player=friday` and `/overlay?player=friday` to separate openings. Use one active input per name. The card disappears after 1.5 seconds without frames. The balance remains visible. The overlay polls every 250 ms.

## Market data

Images are analyzed locally. Card names, sets and numbers or product IDs are sent to data providers for price queries. Pullticker stores the results in `data/.cache/market.json`. A successful lookup is due again after seven days. The last known sale per card, variant and grade is retained until a newer sale is available. The balance uses ungraded Cardmarket trends in euros. Individual sales in their original currency and PSA population counts are separate.

- [Prices by PokeInvest](https://www.pokeinvest.io/) · The [MCP endpoint](https://www.pokeinvest.io/pokemon-card-mcp-server) allows 300 calls per address per day without a key. 60 are reserved for confirmed hits. Background queries run at most once every six minutes. Hits wait at least seven seconds after the preceding query. Pending work and quota usage survive restarts. The importer accepts only matching English products. PSA 10 rankings include only cards with locally available PokeInvest quotes.
- Large collections cannot be completely refreshed every week within the free quota. Provider updates can also lag. While Pullticker is running, `/market.json` returns the status, `/prices.csv` all variants and `/hits.csv` the hits. Use exports privately and respect provider terms and attribution.
- [Cardmarket](https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json) supplies a combined price guide. Start with `PULLTICKER_REFRESH=0 ./start.sh` (PowerShell before starting `$env:PULLTICKER_REFRESH="0"`) to disable automatic market requests. Setup downloads references separately.
- Configure `PULLTICKER_DAILY_LIMIT` and `PULLTICKER_HIT_RESERVE` to adjust the budget. `PULLTICKER_PRICE_TRANSPORT=rest` selects [REST](https://www.pokeinvest.io/data-api), which supports up to 50 daily calls without a key. Setting `POKEINVEST_API_KEY` defaults to REST. Account for the monthly quota when configuring the daily limit.
- `POKEINVEST_BULK_KEY` selects the paid [CSV streams](https://www.pokeinvest.io/bulk-data) in place of individual requests. For optional German sales and populations, [PkmnPrices](https://www.pkmnprices.com/docs/data-coverage) requires both `PKMNPRICES_API_KEY` and `PULLTICKER_PKMN_LANGUAGES=DE`. This may consume many paid credits. The paid integrations were tested with fixtures. Supply secrets only through environment variables.

## Storage and calibration

Local files live in `data/`. To use an existing collection and saved openings elsewhere, set `PULLTICKER_DATA` to that directory before both setup and startup. In that case omit the `data/` prefix from the paths below.

Pulls, corrections and purchase data are stored in `data/sessions/openings.sqlite3`. Stop the service and copy the entire `data/sessions/` directory for a backup. “Start over” clears the current pulls after confirmation and preserves costs. Missing catalog entries are retained. Pack counting is approximate and can miss duplicates or several hits in one pack. Use the controls to correct entries. Each pull keeps its original hit status as prices change. The displayed value follows the price.

For reprints, the full catalogue first checks the set symbol and collector number. If the print is hidden, the set saved in the purchase form can break a tie between similar matches with the same artwork. Select the set, enter the cost (zero is fine) and press “Apply”. Without a purchase, two different ordinary cards counted in quick succession in the same pack and set can break a tie. If the result remains unclear, show the printed number again.

Automatic MEW foil decisions for English 151 cards require local calibration. Provide four high-contrast close-ups of the MEW stamp from your own images, cropped to approximately 32:13, alternating normal and reverse. Restart the service after calibration.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.calibrate normal1.png reverse1.png normal2.png reverse2.png
```

```sh
.venv/bin/python -m scripts.calibrate normal1.png reverse1.png normal2.png reverse2.png
```

The template stays in `data/calibration/mew.npy`. Burning Shadows uses a separate reflection check. Glare and occlusion may affect foil and centering results. Pullticker does not assign PSA grades.

## Known limitations

- Small cards or brief appearances may be missed in the full frame. Try a tighter crop.
- Reprints with a hidden number can be hard to distinguish. You can add missing pulls manually.

## Choose sets

Stop the server before adding sets and restart it afterwards. On Linux and WSL2 replace `.\setup.cmd` with `./setup.sh` in the following examples.

| Task | Command |
| --- | --- |
| List available set IDs, languages and card counts | `.\setup.cmd --list-sets` |
| Add German 151 and Burning Shadows | `.\setup.cmd --sets sv03.5-de sm3-de` |
| Add all available German sets | `.\setup.cmd --sets de` |
| Load all available German and English sets | `.\setup.cmd --full` |

New selections keep previously installed sets. Only TCGdex sets with complete image links are available. Individual downloads may still fail. The full catalogue has about 30,000 cards and needs roughly 4.5 GB of additional space. Existing images are reused and the search index is rebuilt.

## Tests

Run `.\setup.cmd --test` or `./setup.sh --test` to install dependencies and run Python and JavaScript tests without private data or price queries. Use Node.js 22 for JavaScript. `make check` also validates the source archive. `make browser` requires a running server, Chrome and Playwright for Node.

## Project layout

| Directory | Responsibility |
| --- | --- |
| `pullticker/` | Server, inputs, OBS bridge, sessions and opening ledger |
| `pullticker/recognition/` | Card search, tracking, foil and border measurements |
| `pullticker/cards/` | Catalogue, references and search index |
| `pullticker/pricing/` | Providers, weekly refresh and exports |
| `web/` | Overlay, controls and test player |
| `scripts/` | Setup, calibration and maintenance |
| `tests/` | Generated fixtures, Python and browser tests |

The HTTP API accepts a JPEG at `POST /frame` with `Content-Type: image/jpeg`, `X-Player` and `X-Video-Time` in seconds. The optional `X-Crop` defaults to `full`. The response contains `card` and `state.balance` with monetary values in cents.

## License

Pullticker by [Muslix](https://github.com/Muslix) is available under [AGPL-3.0-only](LICENSE) with [section 7 terms and NVIDIA permission](NOTICE). [Contributions](CONTRIBUTING.md). The About section offers the source code. This project is independent of Nintendo and The Pokémon Company. The license covers the code only. Card artwork, including the cards in the screenshots, trademarks, third-party recordings and price data belong to their respective owners.
