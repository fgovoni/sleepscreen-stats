"""python3 -m gerador --dados exemplos/dados.json --saida saida/sleep.bmp [--preview saida/preview.png]"""

import argparse
import os
import sys
from pathlib import Path

from . import bmp, modelo, tela


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gerador", description="Gera o sleep.bmp do Sleepscreen Stats.")
    parser.add_argument("--dados", required=True, help="JSON com os números (ver exemplos/dados.json)")
    parser.add_argument("--saida", required=True, help="caminho do BMP de 2 bits")
    parser.add_argument("--preview", help="PNG opcional para conferir no computador")
    args = parser.parse_args(argv)

    leitura = modelo.carregar(args.dados, instagram=os.environ.get("INSTAGRAM_HANDLE", ""))
    imagem = tela.desenhar(leitura)

    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    bmp.gravar(imagem, saida)
    print(f"BMP gravado em {saida} ({saida.stat().st_size} bytes)")

    if args.preview:
        preview = Path(args.preview)
        preview.parent.mkdir(parents=True, exist_ok=True)
        # O preview passa pelos 4 cinzas do aparelho, para mostrar o que a tela mostra.
        imagem.point(lambda v: bmp.NIVEIS[bmp.nivel(v)]).save(preview)
        print(f"Preview gravado em {preview}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
