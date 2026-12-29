"""O que a imagem mostra, separado de onde os números vêm.

Só números: título e autor do livro nunca entram aqui, porque a imagem é pública.
"""

import json
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Leitura:
    hoje: date
    percentual: float
    paginas_lidas: int
    paginas_total: int
    inicio: date
    hoje_minutos: int = 0
    sequencia_dias: int = 0
    cidade: str = ""
    temp_min: float | None = None
    temp_max: float | None = None
    paginas_por_dia: dict[date, int] = field(default_factory=dict)
    instagram: str = ""
    dispositivo: str = ""


def _data(texto):
    return date.fromisoformat(texto)


def de_dict(dados, instagram="", dispositivo=""):
    livro = dados["livro"]
    clima = dados.get("clima") or {}
    return Leitura(
        hoje=_data(dados["hoje"]),
        percentual=float(livro["percentual"]),
        paginas_lidas=int(livro["paginas_lidas"]),
        paginas_total=int(livro["paginas_total"]),
        inicio=_data(livro["inicio"]),
        hoje_minutos=int(dados.get("hoje_minutos", 0)),
        sequencia_dias=int(dados.get("sequencia_dias", 0)),
        cidade=clima.get("cidade", ""),
        temp_min=clima.get("min"),
        temp_max=clima.get("max"),
        paginas_por_dia={_data(d): int(p) for d, p in (dados.get("dias") or {}).items()},
        instagram=instagram,
        dispositivo=dispositivo,
    )


def carregar(caminho, instagram="", dispositivo=""):
    with open(caminho, encoding="utf-8") as arquivo:
        return de_dict(json.load(arquivo), instagram, dispositivo)
