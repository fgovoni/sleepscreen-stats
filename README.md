# Sleepscreen Stats

Reading stats on the sleep screen of the Xteink X4 Pro running the
[CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader) firmware.

A small Python generator draws a 480x800 dark-mode image (2-bit BMP with the
display's four native grays, ~96 KB) from your CrossPoint Sync stats. A GitHub
Actions workflow publishes it on GitHub Pages, and a CrossPoint plugin downloads
it to `/sleep.bmp` every time the reader goes to sleep.

![Sample sleep screen](docs/exemplo.png)

The screen shows the date and the day's min/max temperature, the book
percentage, a pages bar (read/total, pages left) and a days bar of the same
size (days reading, days left and the estimated finish date at the current
pace), today / pace / streak cards, a heatmap of the current month and your
Instagram handle. The pace is pages read divided by calendar days since you
started the book.

Work in progress. The fork guide (secrets, variables, Pages, plugin setup) comes
with the workflow.

## Run locally

```sh
pip install -r requirements.txt
python3 -m gerador --dados exemplos/dados.json --saida saida/sleep.bmp --preview saida/preview.png
python3 -m unittest -v
```

`exemplos/dados.json` holds sample numbers. Without `--dados`, the generator reads
your CrossPoint Sync account when `CROSSPOINT_SYNC_USER` and `CROSSPOINT_SYNC_KEY`
(the MD5 hex of your Sync password) are set, and the day's min/max from
Open-Meteo; without them it falls back to the sample numbers and says so.
Optional: `SYNC_URL`, `CIDADE`, `LATITUDE`, `LONGITUDE`, `FUSO` (defaults: the
public Sync server, Franca, -20.5386, -47.4008, America/Sao_Paulo). If the Sync
fails, it exits with an error and writes nothing, so the last published image
stays; if the weather fails, the image just has no temperature.

The image shows numbers only, never the book title or author, because it is
public: they come in the Sync answers and are dropped before drawing.

## Plugin

`plugin/sleepscreen-stats/` is the folder to copy to `/plugins/` on the SD card.
On `sleep.enter` it downloads `{image_url}?t=<time>` to `/sleep.bmp` (the
query string skips the Pages cache). Point `image_url` in its `config.json` at
your own fork: `https://<your-user>.github.io/sleepscreen-stats/sleep.bmp`. On
the reader: Settings > Connectivity > Plugins = Enabled, Settings > Display >
Sleep Screen = Custom, and a saved WiFi network. The download needs 20% battery;
when it fails, the previous `/sleep.bmp` stays.

## License

MIT. The bundled Inter font (`gerador/tipografia/`) is under the SIL Open Font
License 1.1; see `gerador/tipografia/OFL.txt`.
