"""Desenho da tela de descanso (480x800, modo escuro, os 4 cinzas do e-ink).

De cima para baixo: data e clima; percentual gigante; barra de páginas e barra
de dias, do mesmo tamanho; cards hoje / ritmo / sequência; heatmap do mês
atual; rodapé com o ícone do Instagram e o @. Sem título nem autor do livro.
"""

from functools import lru_cache
from pathlib import Path

from PIL import ImageDraw, ImageFont

from . import bmp, calculo

PRETO, ESCURO, CLARO, BRANCO = bmp.NIVEIS

MARGEM = 32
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
    _barra(p, 248, "Páginas", f"{leitura.paginas_lidas} / {leitura.paginas_total}",
           prev.fracao_paginas, f"faltam {prev.faltam_paginas}")
    if prev.faltam_dias is None:
        rodape_dias = "faltam —"
    elif prev.faltam_dias == 0:
        rodape_dias = "livro terminado"
    else:
        rodape_dias = f"faltam ~{calculo.plural(prev.faltam_dias, 'dia', 'dias')} · ~{calculo.data_curta(prev.termino)}"
    _barra(p, 330, "Dias", f"lendo há {calculo.plural(prev.dias_lendo, 'dia', 'dias')}",
           prev.fracao_dias, rodape_dias)
    _cards(p, 418, [
        ("hoje", calculo.duracao(leitura.hoje_minutos)),
        ("ritmo", f"{round(prev.ritmo)} pág/dia" if prev.ritmo else "—"),
        ("sequência", calculo.plural(leitura.sequencia_dias, "dia", "dias")),
    ])
    _heatmap(p, 522, leitura)
    _instagram(p, 772, leitura.instagram)
    return imagem


def _cabecalho(p, leitura):
    data = calculo.data_por_extenso(leitura.hoje)
    if leitura.temp_min is None or leitura.temp_max is None:
        clima = leitura.cidade.strip()
    else:
        clima = f"{leitura.cidade}  {round(leitura.temp_min)}° / {round(leitura.temp_max)}°".strip()

    # Data longa + cidade longa (fork de outra cidade): encolhe até caber; no limite, corta a cidade.
    tamanho = 20
    while tamanho > 14 and _largura_cabecalho(p, data, clima, tamanho) > LARGURA_UTIL:
        tamanho -= 1
    while clima and _largura_cabecalho(p, data, clima, tamanho) > LARGURA_UTIL:
        clima = clima[:-2].rstrip() + "…" if len(clima) > 2 else ""
    p.text((MARGEM, 56), data, font=fonte(tamanho, 600), fill=BRANCO, anchor="ls")
    if clima:
        p.text((bmp.LARGURA - MARGEM, 56), clima, font=fonte(tamanho, 500), fill=CLARO, anchor="rs")


def _largura_cabecalho(p, data, clima, tamanho):
    largura = p.textlength(data, font=fonte(tamanho, 600))
    if clima:
        largura += 20 + p.textlength(clima, font=fonte(tamanho, 500))
    return largura


def _percentual(p, leitura):
    numero = str(calculo.percentual_inteiro(leitura.percentual))
    grande = fonte(170, 800)
    base = 222
    x = MARGEM - 6  # compensa o respiro lateral do primeiro algarismo
    p.text((x, base), numero, font=grande, fill=BRANCO, anchor="ls")
    x += p.textlength(numero, font=grande) + 6
    p.text((x, base), "%", font=fonte(64, 600), fill=CLARO, anchor="ls")


def _barra(p, topo, rotulo, valor, fracao, rodape):
    p.text((MARGEM, topo + 18), rotulo, font=fonte(17, 500), fill=CLARO, anchor="ls")
    p.text((bmp.LARGURA - MARGEM, topo + 18), valor, font=fonte(17, 650), fill=BRANCO, anchor="rs")
    y = topo + 28
    altura = 14
    p.rounded_rectangle((MARGEM, y, bmp.LARGURA - MARGEM, y + altura), radius=altura // 2, fill=ESCURO)
    if fracao:
        fim = MARGEM + max(altura, round(LARGURA_UTIL * fracao))
        p.rounded_rectangle((MARGEM, y, fim, y + altura), radius=altura // 2, fill=BRANCO)
    p.text((MARGEM, y + altura + 22), rodape, font=fonte(15, 400), fill=CLARO, anchor="ls")


def _cards(p, topo, itens):
    vao = 12
    largura = (LARGURA_UTIL - vao * (len(itens) - 1)) / len(itens)
    altura = 80
    for i, (rotulo, valor) in enumerate(itens):
        x0 = round(MARGEM + i * (largura + vao))
        x1 = round(x0 + largura)
        p.rounded_rectangle((x0, topo, x1, topo + altura), radius=14, outline=ESCURO, width=2)
        p.text((x0 + 14, topo + 26), rotulo, font=fonte(14, 500), fill=CLARO, anchor="ls")
        tamanho = 24
        while tamanho > 14 and p.textlength(valor, font=fonte(tamanho, 700)) > largura - 28:
            tamanho -= 1
        p.text((x0 + 14, topo + 62), valor, font=fonte(tamanho, 700), fill=BRANCO, anchor="ls")


def _heatmap(p, topo, leitura):
    ano, mes = leitura.hoje.year, leitura.hoje.month
    p.text((MARGEM, topo + 18), calculo.MESES[mes - 1], font=fonte(17, 600), fill=BRANCO, anchor="ls")
    do_mes = {d.day: n for d, n in leitura.paginas_por_dia.items() if (d.year, d.month) == (ano, mes)}
    dias_com_leitura = sum(1 for n in do_mes.values() if n > 0)
    p.text((bmp.LARGURA - MARGEM, topo + 18), calculo.plural(dias_com_leitura, "dia lido", "dias lidos"),
           font=fonte(15, 500), fill=CLARO, anchor="rs")

    vao = 5
    largura = (LARGURA_UTIL - 6 * vao) / 7
    altura = 22
    cabeca = topo + 44
    for coluna, inicial in enumerate(calculo.INICIAIS_SEMANA):
        cx = MARGEM + coluna * (largura + vao) + largura / 2
        p.text((cx, cabeca), inicial, font=fonte(12, 600), fill=CLARO, anchor="ms")

    maximo = max(do_mes.values(), default=0)
    grade = topo + 54
    numero = fonte(11, 600)
    for dia, linha, coluna in calculo.grade_do_mes(ano, mes):
        x0 = round(MARGEM + coluna * (largura + vao))
        x1 = round(x0 + largura)
        y0 = grade + linha * (altura + vao)
        y1 = y0 + altura
        futuro = dia > leitura.hoje.day
        tom = calculo.calor(do_mes.get(dia, 0), maximo)
        if futuro:
            p.rounded_rectangle((x0, y0, x1, y1), radius=5, outline=ESCURO, width=1)
            cor_numero = ESCURO
        elif tom == 0:
            p.rounded_rectangle((x0, y0, x1, y1), radius=5, outline=ESCURO, width=2)
            cor_numero = CLARO
        else:
            p.rounded_rectangle((x0, y0, x1, y1), radius=5, fill=bmp.NIVEIS[tom])
            cor_numero = BRANCO if tom == 1 else PRETO
        if dia == leitura.hoje.day:
            p.rounded_rectangle((x0 - 3, y0 - 3, x1 + 3, y1 + 3), radius=7, outline=BRANCO, width=2)
        p.text((x0 + 6, y1 - 6), str(dia), font=numero, fill=cor_numero, anchor="ls")


def _instagram(p, base, handle):
    handle = handle.strip().lstrip("@")
    if not handle:
        return
    texto = f"@{handle}"
    f = fonte(16, 500)
    lado = 18
    vao = 8
    largura = lado + vao + p.textlength(texto, font=f)
    x = round((bmp.LARGURA - largura) / 2)
    y = base - lado + 3
    # Ícone desenhado aqui: quadrado arredondado, lente e o ponto do flash.
    p.rounded_rectangle((x, y, x + lado, y + lado), radius=5, outline=CLARO, width=2)
    c = lado / 2
    p.ellipse((x + c - 4.5, y + c - 4.5, x + c + 4.5, y + c + 4.5), outline=CLARO, width=2)
    p.ellipse((x + lado - 6, y + 3, x + lado - 3, y + 6), fill=CLARO)
    p.text((x + lado + vao, base), texto, font=f, fill=CLARO, anchor="ls")
