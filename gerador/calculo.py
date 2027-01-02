"""Contas da tela, em funções puras: o desenho só formata o que sai daqui."""

import calendar
import math
from dataclasses import dataclass
from datetime import date, timedelta

DIAS_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
INICIAIS_SEMANA = ("S", "T", "Q", "Q", "S", "S", "D")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro")


@dataclass(frozen=True)
class Previsao:
    dias_lendo: int              # N: dias corridos desde o início, contando hoje
    ritmo: float | None          # páginas por dia; None sem páginas lidas
    faltam_paginas: int          # X
    faltam_dias: int | None      # ~M; None sem ritmo
    termino: date | None         # ~data; None sem ritmo
    fracao_paginas: float        # 0..1, barra de páginas
    fracao_dias: float | None    # 0..1, barra de dias; None sem ritmo


def previsao(leitura):
    dias_lendo = max(1, (leitura.hoje - leitura.inicio).days + 1)
    lidas = max(0, leitura.paginas_lidas)
    total = max(0, leitura.paginas_total)
    faltam_paginas = max(0, total - lidas)

    if total:
        fracao_paginas = min(1.0, lidas / total)
    else:
        fracao_paginas = min(1.0, max(0.0, leitura.percentual / 100))

    ritmo = lidas / dias_lendo if lidas else None
    if faltam_paginas == 0 and total:
        faltam_dias = 0
    elif ritmo:
        faltam_dias = math.ceil(faltam_paginas / ritmo)
    else:
        faltam_dias = None

    termino = leitura.hoje + timedelta(days=faltam_dias) if faltam_dias is not None else None
    fracao_dias = dias_lendo / (dias_lendo + faltam_dias) if faltam_dias is not None else None
    return Previsao(dias_lendo, ritmo, faltam_paginas, faltam_dias, termino, fracao_paginas, fracao_dias)


def percentual_inteiro(valor):
    """Para baixo, para não mostrar 100% antes do fim (99,6 vira 99)."""
    return max(0, min(100, math.floor(valor)))


def data_por_extenso(dia):
    return f"{DIAS_SEMANA[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]}"


def data_curta(dia):
    return f"{dia.day} {MESES[dia.month - 1][:3]}"


def duracao(minutos):
    minutos = max(0, int(minutos))
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60}h{minutos % 60:02d}"


def lido_hoje(minutos, paginas):
    """Minutos de hoje; sem tempo registrado, as páginas de hoje (o leitor nem sempre envia o tempo)."""
    if minutos <= 0 and paginas > 0:
        return f"{paginas} pág"
    return duracao(minutos)


def plural(n, singular, plural_):
    return f"{n} {singular if n == 1 else plural_}"


def grade_do_mes(ano, mes):
    """Dias do mês em (dia, linha, coluna), semana de segunda a domingo."""
    deslocamento, dias = calendar.monthrange(ano, mes)  # segunda = 0
    return [(d, (deslocamento + d - 1) // 7, (deslocamento + d - 1) % 7) for d in range(1, dias + 1)]


def grade_completa(ano, mes):
    """As semanas do mês inteiras, em (data, linha, coluna): as pontas vêm dos meses vizinhos."""
    primeiro = date(ano, mes, 1)
    inicio = primeiro - timedelta(days=primeiro.weekday())
    return [(inicio + timedelta(days=i), i // 7, i % 7) for i in range(7 * linhas_do_mes(ano, mes))]


def linhas_do_mes(ano, mes):
    deslocamento, dias = calendar.monthrange(ano, mes)
    return math.ceil((deslocamento + dias) / 7)


def calor(paginas, maximo):
    """Tom 0..3 do heatmap: 0 sem leitura; 1..3 em terços do maior dia do mês."""
    if paginas <= 0 or maximo <= 0:
        return 0
    return min(3, math.ceil(3 * paginas / maximo))
