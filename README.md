# Sleepscreen Stats

Reading stats on the sleep screen of the Xteink X4 Pro running the
[CrossPoint](https://github.com/crosspoint-reader/crosspoint-reader) firmware.

A small Python generator draws a 480x800 dark-mode image (2-bit BMP with the
display's four native grays, ~96 KB) from your CrossPoint Sync stats. A GitHub
Actions workflow publishes it on GitHub Pages, and a CrossPoint plugin downloads
it to `/sleep.bmp` every time the reader goes to sleep.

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

MIT
