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

`exemplos/dados.json` holds sample numbers. The image shows numbers only, never
the book title or author, because it is public.

## License

MIT. The bundled Inter font (`gerador/tipografia/`) is under the SIL Open Font
License 1.1; see `gerador/tipografia/OFL.txt`.
