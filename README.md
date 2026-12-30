# Sleepscreen Stats

Reading stats on the sleep screen of the Xteink X4 Pro running the
[CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader) firmware.

A small Python generator draws a 480x800 dark-mode image (2-bit BMP with the
display's four native grays, ~96 KB) from your CrossPoint Sync stats. A GitHub
Actions workflow rebuilds it every 30 minutes and publishes it on GitHub Pages,
and a CrossPoint plugin downloads it to `/sleep.bmp` every time the reader goes
to sleep.

![Sample sleep screen](docs/exemplo.png)

The screen shows the date and the day's min/max temperature, the book
percentage, a pages bar (read/total, pages left) and a days bar of the same
size (days reading, days left and the estimated finish date at the current
pace), today / pace / streak cards, a heatmap of the current month, the reader's
name and your Instagram handle. The pace is pages read divided by calendar days since you
started the book.

The image is public, so it shows numbers only, never the book title or author:
they come in the Sync answers and are dropped before drawing.

## Use it: fork guide

You need a GitHub account, a [CrossPoint Sync](https://sync.crosspointreader.com)
account the reader already syncs to, and an X4 Pro on CrossPoint with a saved
WiFi network.

### 1. Fork and turn on Actions and Pages

1. Fork this repository (keep it public: GitHub Pages on a free account needs
   that). You can keep the name `sleepscreen-stats`.
2. In the fork, open the **Actions** tab and click **I understand my workflows,
   go ahead and enable them**. GitHub does not run workflows in a fork until
   you do.
3. **Settings > Pages > Build and deployment > Source: GitHub Actions.**

### 2. Secrets and variables

In **Settings > Secrets and variables > Actions**:

| Kind | Name | Value |
|---|---|---|
| Secret | `CROSSPOINT_SYNC_USER` | your CrossPoint Sync username |
| Secret | `CROSSPOINT_SYNC_KEY` | the MD5 hex of your Sync password (below) |
| Variable | `INSTAGRAM_HANDLE` | handle for the footer, with or without `@` (optional) |
| Variable | `NOME_DISPOSITIVO` | your reader's name, shown in the footer (optional) |
| Variable | `CIDADE` | city name shown next to the temperature (default `Franca`) |
| Variable | `LATITUDE` / `LONGITUDE` | the city's coordinates (default `-20.5386` / `-47.4008`) |
| Variable | `FUSO` | IANA time zone, e.g. `America/Sao_Paulo` (the default) |
| Variable | `SYNC_URL` | only if you run your own Sync server (default: the public one) |

The key is the same one the reader stores; compute it on your computer, not in
any web page:

```sh
printf '%s' 'your-sync-password' | md5sum | cut -d' ' -f1
```

The credentials live only in the secrets: they are never in the repository, in
the image or in the logs. Without them the workflow still runs, publishing the
sample numbers from `exemplos/dados.json` and saying so in the log.

### 3. First image

**Actions > Gerar imagem > Run workflow.** When it finishes, the image is at

```
https://<your-user>.github.io/sleepscreen-stats/sleep.bmp
```

and `https://<your-user>.github.io/sleepscreen-stats/` shows a PNG preview.
From then on it runs every 30 minutes by itself (and on every push to `main`
that touches the generator).

### 4. Plugin on the reader

1. **Actions > Release do plugin > Run workflow**, then download
   `sleepscreen-stats-plugin.zip` from the fork's **Releases**. Its
   `config.json` already points at your fork's Pages address.
   (Or copy `plugin/sleepscreen-stats/` from the repository and set
   `image_url` in its `config.json` to the address above by hand.)
2. Unzip it into `/plugins/` on the SD card, so you end up with
   `/plugins/sleepscreen-stats/device.json`.
3. On the reader: **Settings > Connectivity > Plugins = Enabled** and
   **Settings > Display > Sleep Screen = Custom**.

On every sleep the reader turns WiFi on, downloads `{image_url}?t=<time>` to
`/sleep.bmp` (the query string skips the Pages cache) and shows
"Sleep screen updated". The download needs 20% battery and a saved network in
range; when it fails, the previous `/sleep.bmp` stays.

## What to expect

- **The screen is one sync behind.** The Sync server only learns what you read
  when the reader syncs (Sync Progress, or Sync On Sleep, which uploads *after*
  the sleep screen is drawn). Add up to 30 minutes for the next build (GitHub
  sometimes runs scheduled workflows late). So the sleep screen shows the state
  of a previous sync, not the page you just stopped on.
- **"Book" means the one you are reading:** the last synced book that is at least 5% in, or that
  moved 1% since its first sync. A book you only opened does not take over the screen. Pages are the
  printed-page estimate the server computes, not reader screens.
- **"Today" is reading time;** when Sync has no time for today but has pages, it shows the pages.
- **When something fails:** if the Sync call fails (wrong key, server down,
  timeout), the run fails, nothing is published and the last good image stays.
  If only the weather fails, the image comes out without the temperature.
- **To check what the Sync server had**, open
  `https://<your-user>.github.io/sleepscreen-stats/estado.json`: the synced position and the book
  statistics, each with its time, and the numbers drawn. It is public, like the image, and has no
  title or device name.
- **GitHub pauses scheduled workflows** in a public repository after 60 days
  without activity. If the image stops changing, open **Actions** and enable
  *Gerar imagem* again.

## Run locally

```sh
pip install -r requirements.txt
python3 -m gerador --dados exemplos/dados.json --saida saida/sleep.bmp --preview saida/preview.png
python3 -m unittest -v
python3 scripts/empacotar_plugin.py --repositorio <your-user>/sleepscreen-stats
```

Without `--dados`, the generator reads the same environment variables as the
workflow (table above) and falls back to the sample numbers when the two
secrets are missing.

## License

MIT. The bundled Inter font (`gerador/tipografia/`) is under the SIL Open Font
License 1.1; see `gerador/tipografia/OFL.txt`.
