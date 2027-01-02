"""Busca os números na CrossPoint Sync e o clima no Open-Meteo.

Monta o mesmo dict de `exemplos/dados.json`, que `modelo.de_dict` consome. Título, autor e
nome do arquivo chegam nas respostas da Sync e ficam de fora: nada além de números sai daqui.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from . import calculo

SYNC_PADRAO = "https://sync.crosspointreader.com"
OPEN_METEO_PADRAO = "https://api.open-meteo.com"
TIMEOUT = 20

# Abrir um livro já o põe no topo da Sync. Ele só vira o livro da tela com leitura de verdade:
# posição a partir de MINIMO_LIDO, ou avanço de pelo menos MINIMO_AVANCO desde a 1ª sincronização.
MINIMO_LIDO = 0.05
MINIMO_AVANCO = 0.01


class ErroSync(Exception):
    """A Sync não respondeu como devia: melhor não publicar imagem nova do que publicar zeros."""


@dataclass
class Config:
    usuario: str
    chave: str
    sync_url: str = SYNC_PADRAO
    cidade: str = "Franca"
    latitude: str = "-20.5386"
    longitude: str = "-47.4008"
    fuso: str = "America/Sao_Paulo"
    open_meteo_url: str = OPEN_METEO_PADRAO
    timeout: float = TIMEOUT
    espera_paginas: float = 4


def config_do_ambiente(env):
    """Config a partir das variáveis do Actions; None sem usuário e chave (usa os dados de exemplo)."""
    usuario = env.get("CROSSPOINT_SYNC_USER", "").strip()
    chave = env.get("CROSSPOINT_SYNC_KEY", "").strip()
    if not usuario or not chave:
        return None
    padrao = Config(usuario, chave)
    return Config(
        usuario=usuario,
        chave=chave,
        sync_url=(env.get("SYNC_URL") or padrao.sync_url).rstrip("/"),
        cidade=env.get("CIDADE") or padrao.cidade,
        latitude=env.get("LATITUDE") or padrao.latitude,
        longitude=env.get("LONGITUDE") or padrao.longitude,
        fuso=env.get("FUSO") or padrao.fuso,
        open_meteo_url=(env.get("OPEN_METEO_URL") or padrao.open_meteo_url).rstrip("/"),
    )


def _get(url, cabecalhos, timeout):
    pedido = urllib.request.Request(url, headers={"Accept": "application/json", **cabecalhos})
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        return json.load(resposta)


class _Sync:
    def __init__(self, cfg):
        self.cfg = cfg

    def get(self, caminho, **parametros):
        url = f"{self.cfg.sync_url}{caminho}"
        if parametros:
            url += "?" + urllib.parse.urlencode(parametros)
        cabecalhos = {"x-auth-user": self.cfg.usuario, "x-auth-key": self.cfg.chave}
        try:
            return _get(url, cabecalhos, self.cfg.timeout)
        except urllib.error.HTTPError as erro:
            if erro.code == 401:
                raise ErroSync("a Sync recusou usuário e chave (401): confira os secrets") from None
            if erro.code == 404:
                return None
            raise ErroSync(f"a Sync respondeu {erro.code} em {caminho}") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as erro:
            # Sem o URL inteiro na mensagem e sem os cabeçalhos: o log do Actions é público.
            raise ErroSync(f"a Sync não respondeu em {caminho}: {type(erro).__name__}") from None


def _dia(timestamp, zona):
    return datetime.fromtimestamp(timestamp, zona).date()


def escolher_livro(itens, atividade):
    """O livro em leitura: o sincronizado por último que não foi só aberto, pausado nem largado."""
    trechos = {}
    for dia in atividade.get("days") or []:
        for livro in dia.get("books") or []:
            if livro.get("from") is not None and livro.get("to") is not None:
                de, ate = trechos.get(livro["document"], (livro["from"], livro["to"]))
                trechos[livro["document"]] = min(de, livro["from"]), max(ate, livro["to"])
    for item in itens:
        if item.get("status") in ("paused", "dnf"):
            continue
        de, ate = trechos.get(item["document"], (0, 0))
        if (item.get("percentage") or 0) >= MINIMO_LIDO or ate - de >= MINIMO_AVANCO:
            return item
    return itens[0]


def buscar_leitura(cfg, agora):
    """Os números do livro em leitura, do dia, da sequência e do mês atual."""
    zona = agora.tzinfo
    tz = -int(agora.utcoffset().total_seconds() // 60)  # à moda do getTimezoneOffset(): São Paulo = 180
    sync = _Sync(cfg)
    hoje = agora.date()

    progresso = sync.get("/api/v1/progress", limit=20)
    itens = (progresso or {}).get("items") or []
    if not itens:
        raise ErroSync("nenhum livro sincronizado na conta")
    atividade = sync.get("/api/v1/stats/activity", tz=tz) or {}
    item = escolher_livro(itens, atividade)
    documento = item["document"]

    caminho_livro = f"/api/v1/stats/books/{urllib.parse.quote(documento, safe='')}/activity"
    livro = sync.get(caminho_livro, tz=tz)
    if livro and livro.get("page_count") is None and (atividade.get("page_counts_pending") or 0) > 0:
        # O total de páginas é buscado online pelo servidor; uma segunda chance depois de uns segundos.
        time.sleep(cfg.espera_paginas)
        livro = sync.get(caminho_livro, tz=tz)
    visao = sync.get("/api/v1/stats/overview", tz=tz) or {}

    if livro:
        fracao = livro.get("percentage")
        paginas_total = livro.get("page_count") or 0
        paginas_lidas = livro.get("pages_read") or 0
        inicio = _dia(livro["started_at"], zona) if livro.get("started_at") else hoje
    else:  # o servidor ainda não montou a história do livro: o percentual do progresso basta
        fracao = item.get("percentage")
        paginas_total = item.get("page_count") or 0
        paginas_lidas = round((fracao or 0) * paginas_total)
        inicio = hoje

    visiveis = {data.isoformat() for data, _, _ in calculo.grade_completa(hoje.year, hoje.month)}
    dias = {
        d["day"]: int(d.get("pages") or 0)
        for d in atividade.get("days") or []
        if d.get("day") in visiveis
    }

    return {
        "hoje": hoje.isoformat(),
        "livro": {
            "percentual": round(float(fracao or 0) * 100, 2),
            "paginas_lidas": int(paginas_lidas),
            "paginas_total": int(paginas_total),
            "inicio": min(inicio, hoje).isoformat(),
        },
        "hoje_minutos": int(visao.get("today_seconds") or 0) // 60,
        "sequencia_dias": int(visao.get("current_streak") or 0),
        "dias": dias,
    }


def buscar_clima(cfg, hoje):
    """Mínima e máxima do dia; None se o Open-Meteo falhar (a imagem sai sem temperatura)."""
    parametros = urllib.parse.urlencode({
        "latitude": cfg.latitude,
        "longitude": cfg.longitude,
        "daily": "temperature_2m_min,temperature_2m_max",
        "timezone": cfg.fuso,
        "start_date": hoje.isoformat(),
        "end_date": hoje.isoformat(),
    })
    try:
        dados = _get(f"{cfg.open_meteo_url}/v1/forecast?{parametros}", {}, cfg.timeout)
        diario = dados["daily"]
        minima, maxima = diario["temperature_2m_min"][0], diario["temperature_2m_max"][0]
        if minima is None or maxima is None:
            return None
        return float(minima), float(maxima)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def buscar(cfg, agora=None):
    """O dict completo (formato de exemplos/dados.json). Levanta ErroSync se a Sync falhar."""
    agora = agora or datetime.now(ZoneInfo(cfg.fuso))
    dados = buscar_leitura(cfg, agora)
    clima = {"cidade": cfg.cidade}
    temperaturas = buscar_clima(cfg, agora.date())
    if temperaturas:
        clima["min"], clima["max"] = temperaturas
    dados["clima"] = clima
    return dados


def estado(cfg, dados, agora):
    """O que a Sync tinha gravado nesta geração, para conferir de fora (estado.json, público).

    Só números e horários: nem título, nem hash do livro, nem nome ou id de aparelho.
    """
    zona = agora.tzinfo

    def hora(timestamp):
        return datetime.fromtimestamp(timestamp, zona).isoformat() if timestamp else None

    sync = _Sync(cfg)
    itens = (sync.get("/api/v1/progress", limit=20) or {}).get("items") or []
    if not itens:
        raise ErroSync("nenhum livro sincronizado na conta")
    tz = -int(agora.utcoffset().total_seconds() // 60)
    item = escolher_livro(itens, sync.get("/api/v1/stats/activity", tz=tz) or {})
    documento = urllib.parse.quote(item["document"], safe="")
    livro = sync.get(f"/api/v1/stats/books/{documento}/activity", tz=tz) or {}
    geral = sync.get("/api/v1/stats/overview", tz=tz) or {}
    return {
        "gerado_em": agora.isoformat(timespec="seconds"),
        "ultima_sincronizacao": {"percentual": _cem(itens[0].get("percentage")),
                                 "em": hora(itens[0].get("timestamp")),
                                 "e_o_livro_da_tela": itens[0] is item},
        "posicao": {"percentual": _cem(item.get("percentage")), "sincronizada_em": hora(item.get("timestamp"))},
        "estatistica": {"percentual": _cem(livro.get("percentage")), "ultima_em": hora(livro.get("last_at"))},
        # Tempo medido pelo leitor. Tudo em 0 = nenhuma sessão de leitura chegou à Sync.
        "tempo": {"sessoes": geral.get("sessions"), "segundos_hoje": geral.get("today_seconds"),
                  "segundos_7_dias": geral.get("week_seconds"), "segundos_total": geral.get("seconds")},
        "imagem": {
            "percentual": dados["livro"]["percentual"],
            "paginas_lidas": dados["livro"]["paginas_lidas"],
            "paginas_total": dados["livro"]["paginas_total"],
            "hoje_minutos": dados["hoje_minutos"],
            "hoje_paginas": dados["dias"].get(dados["hoje"], 0),
            "sequencia_dias": dados["sequencia_dias"],
        },
    }


def _cem(fracao):
    return None if fracao is None else round(float(fracao) * 100, 2)
