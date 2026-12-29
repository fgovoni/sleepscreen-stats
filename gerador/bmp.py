"""BMP de 2 bits com a paleta nativa do e-ink do Xteink X4 (0, 85, 170, 255).

O CrossPoint desenha esse formato direto na tela de descanso, sem conversão nem
cache, quando a imagem tem o tamanho exato da tela (SleepActivity.cpp e
Bitmap.cpp do crosspoint-reader). Cada byte guarda 4 pixels, o da esquerda nos
bits altos; as linhas vão de baixo para cima, com padding para múltiplo de 4.
"""

import struct

from PIL import Image

LARGURA = 480
ALTURA = 800
NIVEIS = (0, 85, 170, 255)

_CABECALHO = 14
_DIB = 40
_PALETA = 4 * len(NIVEIS)


def bytes_por_linha(largura):
    return (largura * 2 + 31) // 32 * 4


def nivel(valor):
    """Índice 0..3 do cinza nativo mais próximo de um valor 0..255."""
    return min(3, (int(valor) + 42) // 85)


def codificar(imagem):
    """Converte uma imagem Pillow no BMP de 2 bits; devolve os bytes do arquivo."""
    cinza = imagem.convert("L")
    largura, altura = cinza.size
    por_linha = bytes_por_linha(largura)
    tabela = bytes(nivel(v) for v in range(256))
    pixels = cinza.tobytes().translate(tabela)

    dados = bytearray(por_linha * altura)
    for y in range(altura):
        origem = pixels[y * largura:(y + 1) * largura]
        destino = (altura - 1 - y) * por_linha
        for x in range(0, largura, 4):
            grupo = origem[x:x + 4]
            byte = 0
            for i, indice in enumerate(grupo):
                byte |= indice << (6 - 2 * i)
            dados[destino + x // 4] = byte

    deslocamento = _CABECALHO + _DIB + _PALETA
    tamanho = deslocamento + len(dados)
    cabecalho = struct.pack("<2sIHHI", b"BM", tamanho, 0, 0, deslocamento)
    dib = struct.pack(
        "<IiiHHIIiiII",
        _DIB, largura, altura, 1, 2, 0, len(dados), 2835, 2835, len(NIVEIS), len(NIVEIS),
    )
    paleta = b"".join(bytes((v, v, v, 0)) for v in NIVEIS)
    return cabecalho + dib + paleta + bytes(dados)


def gravar(imagem, caminho):
    with open(caminho, "wb") as arquivo:
        arquivo.write(codificar(imagem))


def ler(conteudo):
    """Lê de volta um BMP de 2 bits deste módulo; devolve (largura, altura, linhas de índices)."""
    if conteudo[:2] != b"BM":
        raise ValueError("não é BMP")
    deslocamento = struct.unpack_from("<I", conteudo, 10)[0]
    largura, altura = struct.unpack_from("<ii", conteudo, 18)
    bits = struct.unpack_from("<H", conteudo, 28)[0]
    if bits != 2:
        raise ValueError(f"esperava 2 bits por pixel, veio {bits}")
    de_cima = altura < 0
    altura = abs(altura)
    por_linha = bytes_por_linha(largura)
    linhas = []
    for y in range(altura):
        linha_arquivo = y if de_cima else altura - 1 - y
        inicio = deslocamento + linha_arquivo * por_linha
        bruto = conteudo[inicio:inicio + por_linha]
        linhas.append([(bruto[x // 4] >> (6 - 2 * (x % 4))) & 3 for x in range(largura)])
    return largura, altura, linhas


def nova_tela(cor=0):
    return Image.new("L", (LARGURA, ALTURA), cor)
