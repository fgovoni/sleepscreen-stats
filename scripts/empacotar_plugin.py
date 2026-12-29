"""python3 scripts/empacotar_plugin.py [--repositorio dono/nome] [--saida arquivo.zip]

Zips plugin/sleepscreen-stats/ for the release, with config.json pointing at the
GitHub Pages address of the repository that builds it (GITHUB_REPOSITORY in the
Actions), so a fork's release already downloads the fork's own image. The zip
holds the sleepscreen-stats/ folder, ready to unzip into /plugins/ on the SD card.
"""

import argparse
import json
import os
import re
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "plugin" / "sleepscreen-stats"
SAIDA = RAIZ / "saida" / "sleepscreen-stats-plugin.zip"
# Data fixa nas entradas: o mesmo conteudo da sempre o mesmo zip.
DATA_FIXA = (2026, 1, 1, 0, 0, 0)
REPOSITORIO = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")


def url_do_pages(repositorio):
    """https://<dono>.github.io/<nome>/sleep.bmp; the <dono>.github.io repo is served at the root."""
    if not REPOSITORIO.match(repositorio or ""):
        raise ValueError(f"repositorio invalido: {repositorio!r} (esperado dono/nome)")
    dono, nome = repositorio.split("/")
    host = f"{dono.lower()}.github.io"
    if nome.lower() == host:
        return f"https://{host}/sleep.bmp"
    return f"https://{host}/{nome}/sleep.bmp"


def empacotar(saida, image_url, pasta=PASTA):
    """Writes the zip and returns the plugin version from manifest.json."""
    config = json.loads((pasta / "config.json").read_text(encoding="utf-8"))
    config["image_url"] = image_url
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as zf:
        for arquivo in sorted(p for p in pasta.iterdir() if p.is_file()):
            if arquivo.name == "config.json":
                dados = (json.dumps(config, indent=2) + "\n").encode("utf-8")
            else:
                dados = arquivo.read_bytes()
            info = zipfile.ZipInfo(f"{pasta.name}/{arquivo.name}", DATA_FIXA)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, dados)
    return json.loads((pasta / "manifest.json").read_text(encoding="utf-8"))["version"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Empacota o plugin para a release.")
    parser.add_argument("--repositorio", default=os.environ.get("GITHUB_REPOSITORY"),
                        help="dono/nome do repositorio no GitHub (padrao: GITHUB_REPOSITORY)")
    parser.add_argument("--saida", default=str(SAIDA), help="caminho do zip")
    args = parser.parse_args(argv)
    try:
        url = url_do_pages(args.repositorio)
    except ValueError as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1
    versao = empacotar(args.saida, url)
    print(f"{args.saida}: plugin v{versao}, image_url {url}")
    saida_gh = os.environ.get("GITHUB_OUTPUT")
    if saida_gh:
        with open(saida_gh, "a", encoding="utf-8") as arquivo:
            arquivo.write(f"versao={versao}\nzip={args.saida}\nurl={url}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
