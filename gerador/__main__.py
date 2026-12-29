"""python3 -m gerador --saida saida/sleep.bmp [--preview saida/preview.png] [--dados arquivo.json]
                    [--estado saida/estado.json]

Sem --dados: com CROSSPOINT_SYNC_USER e CROSSPOINT_SYNC_KEY no ambiente, busca na Sync e no
Open-Meteo; sem eles, usa exemplos/dados.json e avisa.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import bmp, fontes, modelo, tela

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "dados.json"


def _dados(args):
    if args.dados:
        with open(args.dados, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    cfg = fontes.config_do_ambiente(os.environ)
    if cfg is None:
        print("aviso: sem CROSSPOINT_SYNC_USER/CROSSPOINT_SYNC_KEY, usando os dados de exemplo", file=sys.stderr)
        with open(EXEMPLO, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    dados = fontes.buscar(cfg)
    if "min" not in dados["clima"]:
        print("aviso: clima indisponível, a imagem sai sem temperatura", file=sys.stderr)
    return dados


def _gravar_estado(caminho, dados):
    """Diagnóstico: uma falha aqui avisa e não impede a imagem de sair."""
    cfg = fontes.config_do_ambiente(os.environ)
    if cfg is None:
        return
    try:
        estado = fontes.estado(cfg, dados, datetime.now(ZoneInfo(cfg.fuso)))
    except fontes.ErroSync as erro:
        print(f"aviso: sem estado.json: {erro}", file=sys.stderr)
        return
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(estado, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="gerador", description="Gera o sleep.bmp do Sleepscreen Stats.")
    parser.add_argument("--dados", help="JSON com os números (ver exemplos/dados.json); sem ele, busca na Sync")
    parser.add_argument("--saida", required=True, help="caminho do BMP de 2 bits")
    parser.add_argument("--preview", help="PNG opcional para conferir no computador")
    parser.add_argument("--estado", help="JSON opcional com o que a Sync tinha gravado (só números e horários)")
    args = parser.parse_args(argv)

    try:
        dados = _dados(args)
    except fontes.ErroSync as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1
    leitura = modelo.de_dict(dados, instagram=os.environ.get("INSTAGRAM_HANDLE", ""),
                             dispositivo=os.environ.get("NOME_DISPOSITIVO", ""))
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

    if args.estado and not args.dados:
        _gravar_estado(Path(args.estado), dados)
    return 0


if __name__ == "__main__":
    sys.exit(main())
