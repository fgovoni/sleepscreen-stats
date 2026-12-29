"""Desenho da tela de descanso.

Provisório (F1): fundo preto e o percentual em branco no centro. O layout
completo entra na F2.
"""

from PIL import ImageDraw, ImageFont

from . import bmp

PRETO = 0
BRANCO = 255


def desenhar(leitura):
    imagem = bmp.nova_tela(PRETO)
    pincel = ImageDraw.Draw(imagem)
    fonte = ImageFont.load_default(size=160)
    texto = f"{round(leitura.percentual)}%"
    pincel.text((bmp.LARGURA / 2, bmp.ALTURA / 2), texto, font=fonte, fill=BRANCO, anchor="mm")
    return imagem
