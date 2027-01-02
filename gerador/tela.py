"""Desenho da tela de descanso (480x800, modo escuro, os 4 cinzas do e-ink).

De cima para baixo: data e clima; percentual gigante; barra de páginas e barra
de dias, do mesmo tamanho; cards hoje / ritmo / sequência; heatmap do mês
atual; rodapé com o nome do aparelho e o @ do Instagram. Sem título nem autor do livro.
"""

from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

from . import bmp, calculo

PRETO, ESCURO, CLARO, BRANCO = bmp.NIVEIS

MARGEM = 24
LARGURA_UTIL = bmp.LARGURA - 2 * MARGEM

_FONTE = Path(__file__).resolve().parent / "tipografia" / "InterVariable.ttf"


@lru_cache(maxsize=None)
def fonte(tamanho, peso=400):
    """Inter variável no peso pedido, com o tamanho óptico acompanhando o tamanho."""
    f = ImageFont.truetype(str(_FONTE), tamanho)
    valores = []
    for eixo in f.get_variation_axes():
        nome = eixo["name"]
        nome = nome.decode() if isinstance(nome, bytes) else str(nome)
        alvo = peso if nome.lower().startswith("weight") else tamanho if "optical" in nome.lower() else eixo["default"]
        valores.append(max(eixo["minimum"], min(eixo["maximum"], alvo)))
    f.set_variation_by_axes(valores)
    return f


def desenhar(leitura):
    imagem = bmp.nova_tela(PRETO)
    p = ImageDraw.Draw(imagem)
    prev = calculo.previsao(leitura)

    _cabecalho(p, leitura)
    _percentual(p, leitura)
    if leitura.paginas_total > 0:
        paginas, rodape_paginas = f"{leitura.paginas_lidas} / {leitura.paginas_total}", f"faltam {prev.faltam_paginas}"
    else:  # a Sync ainda não sabe quantas páginas o livro tem
        paginas, rodape_paginas = "—", "total de páginas indisponível"
    _barra(p, 184, "Páginas", paginas, prev.fracao_paginas, rodape_paginas)
    if prev.faltam_dias is None:
        rodape_dias = "faltam —"
    elif prev.faltam_dias == 0:
        rodape_dias = "livro terminado"
    else:
        rodape_dias = f"faltam ~{calculo.plural(prev.faltam_dias, 'dia', 'dias')} · ~{calculo.data_curta(prev.termino)}"
    _barra(p, 274, "Dias", f"lendo há {calculo.plural(prev.dias_lendo, 'dia', 'dias')}",
           prev.fracao_dias, rodape_dias)
    _cards(p, 364, [
        ("hoje", calculo.lido_hoje(leitura.hoje_minutos, leitura.paginas_por_dia.get(leitura.hoje, 0))),
        ("ritmo", f"{round(prev.ritmo)} pág/dia" if prev.ritmo else "—"),
        ("sequência", calculo.plural(leitura.sequencia_dias, "dia", "dias")),
    ])
    _heatmap(p, 460, leitura)
    _rodape(p, 782, leitura.dispositivo, leitura.instagram)
    return imagem


def _cabecalho(p, leitura):
    data = calculo.data_por_extenso(leitura.hoje)
    if leitura.temp_min is None or leitura.temp_max is None:
        clima = leitura.cidade.strip()
    else:
        clima = f"{leitura.cidade}  {round(leitura.temp_min)}° / {round(leitura.temp_max)}°".strip()

    # Data longa + cidade longa (fork de outra cidade): encolhe até caber; no limite, corta a cidade.
    tamanho = 22
    while tamanho > 14 and _largura_cabecalho(p, data, clima, tamanho) > LARGURA_UTIL:
        tamanho -= 1
    while clima and _largura_cabecalho(p, data, clima, tamanho) > LARGURA_UTIL:
        clima = clima[:-2].rstrip() + "…" if len(clima) > 2 else ""
    p.text((MARGEM, 46), data, font=fonte(tamanho, 600), fill=BRANCO, anchor="ls")
    if clima:
        p.text((bmp.LARGURA - MARGEM, 46), clima, font=fonte(tamanho, 600), fill=CLARO, anchor="rs")


def _largura_cabecalho(p, data, clima, tamanho):
    largura = p.textlength(data, font=fonte(tamanho, 600))
    if clima:
        largura += 20 + p.textlength(clima, font=fonte(tamanho, 600))
    return largura


def _percentual(p, leitura):
    numero = str(calculo.percentual_inteiro(leitura.percentual))
    grande = fonte(140, 800)
    base = 168
    x = MARGEM - 6  # compensa o respiro lateral do primeiro algarismo
    p.text((x, base), numero, font=grande, fill=BRANCO, anchor="ls")
    x += p.textlength(numero, font=grande) + 6
    p.text((x, base), "%", font=fonte(56, 600), fill=CLARO, anchor="ls")


def _barra(p, topo, rotulo, valor, fracao, rodape):
    p.text((MARGEM, topo + 22), rotulo, font=fonte(24, 600), fill=CLARO, anchor="ls")
    p.text((bmp.LARGURA - MARGEM, topo + 22), valor, font=fonte(24, 700), fill=BRANCO, anchor="rs")
    y = topo + 33
    altura = 14
    p.rounded_rectangle((MARGEM, y, bmp.LARGURA - MARGEM, y + altura), radius=altura // 2, fill=ESCURO)
    if fracao:
        fim = MARGEM + max(altura, round(LARGURA_UTIL * fracao))
        p.rounded_rectangle((MARGEM, y, fim, y + altura), radius=altura // 2, fill=BRANCO)
    p.text((MARGEM, y + altura + 24), rodape, font=fonte(21, 600), fill=BRANCO, anchor="ls")


def _cards(p, topo, itens):
    vao = 10
    respiro = 11
    largura = (LARGURA_UTIL - vao * (len(itens) - 1)) / len(itens)
    altura = 82
    for i, (rotulo, valor) in enumerate(itens):
        x0 = round(MARGEM + i * (largura + vao))
        x1 = round(x0 + largura)
        p.rounded_rectangle((x0, topo, x1, topo + altura), radius=14, outline=CLARO, width=2)
        p.text((x0 + respiro, topo + 29), rotulo, font=fonte(20, 600), fill=CLARO, anchor="ls")
        tamanho = 29
        while tamanho > 14 and p.textlength(valor, font=fonte(tamanho, 700)) > largura - 2 * respiro:
            tamanho -= 1
        p.text((x0 + respiro, topo + 66), valor, font=fonte(tamanho, 700), fill=BRANCO, anchor="ls")


def _heatmap(p, topo, leitura):
    ano, mes = leitura.hoje.year, leitura.hoje.month
    p.text((MARGEM, topo + 20), calculo.MESES[mes - 1], font=fonte(24, 700), fill=BRANCO, anchor="ls")
    do_mes = {d.day: n for d, n in leitura.paginas_por_dia.items() if (d.year, d.month) == (ano, mes)}
    dias_com_leitura = sum(1 for n in do_mes.values() if n > 0)
    p.text((bmp.LARGURA - MARGEM, topo + 20), calculo.plural(dias_com_leitura, "dia lido", "dias lidos"),
           font=fonte(21, 600), fill=CLARO, anchor="rs")

    vao = 5
    largura = (LARGURA_UTIL - 6 * vao) / 7
    # A grade ocupa a mesma área em qualquer mês: com menos semanas, casas mais altas.
    linhas = calculo.linhas_do_mes(ano, mes)
    altura = min(41, (228 - (linhas - 1) * vao) // linhas)
    cabeca = topo + 46
    for coluna, inicial in enumerate(calculo.INICIAIS_SEMANA):
        cx = MARGEM + coluna * (largura + vao) + largura / 2
        p.text((cx, cabeca), inicial, font=fonte(18, 700), fill=CLARO, anchor="ms")

    completa = calculo.grade_completa(ano, mes)
    paginas = {data: leitura.paginas_por_dia.get(data, 0) for data, _, _ in completa}
    maximo = max(do_mes.values(), default=0)
    grade = topo + 56
    numero, numero_vizinho = fonte(21, 700), fonte(18, 500)
    for data, linha, coluna in completa:
        x0 = round(MARGEM + coluna * (largura + vao))
        x1 = round(x0 + largura)
        y0 = grade + linha * (altura + vao)
        y1 = y0 + altura
        centro = ((x0 + x1) / 2, (y0 + y1) / 2)
        if data.month != mes:  # mês vizinho: número menor e, se houve leitura, casa escura
            if paginas[data] > 0:
                p.rounded_rectangle((x0, y0, x1, y1), radius=7, fill=ESCURO)
            p.text((centro[0], centro[1] + 7), str(data.day), font=numero_vizinho, fill=CLARO, anchor="ms")
            continue
        tom = calculo.calor(paginas[data], maximo)
        if data > leitura.hoje:  # ainda vai chegar: só o número, sem casa
            cor_numero = BRANCO
        elif tom == 0:
            p.rounded_rectangle((x0, y0, x1, y1), radius=7, outline=ESCURO, width=2)
            cor_numero = BRANCO
        else:
            p.rounded_rectangle((x0, y0, x1, y1), radius=7, fill=bmp.NIVEIS[tom])
            cor_numero = BRANCO if tom == 1 else PRETO
        if data == leitura.hoje:
            p.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=9, outline=BRANCO, width=2)
        p.text((centro[0], centro[1] + 8), str(data.day), font=numero, fill=cor_numero, anchor="ms")


def _rodape(p, base, dispositivo, handle):
    """Aparelho à esquerda e @ à direita; sozinho, qualquer um dos dois fica no centro."""
    dispositivo = " ".join(dispositivo.split())
    handle = handle.strip().lstrip("@")
    arroba = f"@{handle}" if handle else ""
    lado, vao, entre = 22, 8, 24

    def larguras(tamanho):
        nome = p.textlength(dispositivo, font=fonte(tamanho, 700)) if dispositivo else 0
        rede = lado + vao + p.textlength(arroba, font=fonte(tamanho, 600)) if arroba else 0
        return nome, rede

    def cabe(tamanho):
        nome, rede = larguras(tamanho)
        return nome + rede + (entre if nome and rede else 0) <= LARGURA_UTIL

    tamanho = 23
    while tamanho > 16 and not cabe(tamanho):
        tamanho -= 1
    while dispositivo and not cabe(tamanho):
        dispositivo = dispositivo[:-2].rstrip() + "…" if len(dispositivo) > 2 else ""
    nome, rede = larguras(tamanho)

    if dispositivo:
        x = MARGEM if arroba else (bmp.LARGURA - nome) / 2
        p.text((x, base), dispositivo, font=fonte(tamanho, 700), fill=BRANCO, anchor="ls")
    if arroba:
        x = round(bmp.LARGURA - MARGEM - rede if dispositivo else (bmp.LARGURA - rede) / 2)
        _icone_instagram(p, x, base - lado + 3, lado)
        p.text((x + lado + vao, base), arroba, font=fonte(tamanho, 600), fill=CLARO, anchor="ls")


def _icone_instagram(p, x, y, lado):
    # Desenhado aqui: quadrado arredondado, lente e o ponto do flash.
    p.rounded_rectangle((x, y, x + lado, y + lado), radius=6, outline=CLARO, width=2)
    c = lado / 2
    p.ellipse((x + c - 5, y + c - 5, x + c + 5, y + c + 5), outline=CLARO, width=2)
    p.ellipse((x + lado - 7, y + 4, x + lado - 4, y + 7), fill=CLARO)
