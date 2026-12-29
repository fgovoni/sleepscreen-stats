import struct
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from gerador import bmp, modelo, tela
from gerador.__main__ import main

RAIZ = Path(__file__).resolve().parent.parent
EXEMPLO = RAIZ / "exemplos" / "dados.json"
TAMANHO_ESPERADO = 14 + 40 + 16 + 120 * 800  # 96 070 bytes


class CabecalhoTest(unittest.TestCase):
    def setUp(self):
        self.conteudo = bmp.codificar(bmp.nova_tela(0))

    def test_tamanho_do_arquivo(self):
        self.assertEqual(len(self.conteudo), TAMANHO_ESPERADO)
        self.assertEqual(struct.unpack_from("<I", self.conteudo, 2)[0], TAMANHO_ESPERADO)

    def test_campos_que_o_crosspoint_le(self):
        c = self.conteudo
        self.assertEqual(c[:2], b"BM")
        self.assertEqual(struct.unpack_from("<I", c, 10)[0], 70)  # bfOffBits
        self.assertEqual(struct.unpack_from("<I", c, 14)[0], 40)  # biSize
        self.assertEqual(struct.unpack_from("<ii", c, 18), (480, 800))
        self.assertEqual(struct.unpack_from("<H", c, 26)[0], 1)  # planes
        self.assertEqual(struct.unpack_from("<H", c, 28)[0], 2)  # biBitCount
        self.assertEqual(struct.unpack_from("<I", c, 30)[0], 0)  # BI_RGB
        self.assertEqual(struct.unpack_from("<I", c, 34)[0], 120 * 800)
        self.assertEqual(struct.unpack_from("<I", c, 46)[0], 4)  # cores usadas

    def test_paleta_nativa(self):
        paleta = [tuple(self.conteudo[54 + 4 * i:58 + 4 * i]) for i in range(4)]
        self.assertEqual(paleta, [(0, 0, 0, 0), (85, 85, 85, 0), (170, 170, 170, 0), (255, 255, 255, 0)])


class PixelTest(unittest.TestCase):
    def test_niveis(self):
        self.assertEqual([bmp.nivel(v) for v in (0, 42, 43, 85, 127, 128, 170, 212, 213, 255)],
                         [0, 0, 1, 1, 1, 2, 2, 2, 3, 3])

    def test_ida_e_volta_com_orientacao(self):
        imagem = bmp.nova_tela(0)
        imagem.putpixel((0, 0), 255)      # canto de cima à esquerda
        imagem.putpixel((1, 0), 85)
        imagem.putpixel((479, 799), 170)  # canto de baixo à direita
        largura, altura, linhas = bmp.ler(bmp.codificar(imagem))
        self.assertEqual((largura, altura), (480, 800))
        self.assertEqual(linhas[0][:3], [3, 1, 0])
        self.assertEqual(linhas[799][479], 2)
        self.assertEqual(linhas[799][478], 0)

    def test_primeiro_byte_do_arquivo_e_o_canto_de_baixo(self):
        imagem = bmp.nova_tela(0)
        imagem.putpixel((0, 799), 255)
        conteudo = bmp.codificar(imagem)
        self.assertEqual(conteudo[70], 0b11000000)

    def test_largura_que_precisa_de_padding(self):
        imagem = Image.new("L", (5, 2), 255)
        conteudo = bmp.codificar(imagem)
        self.assertEqual(bmp.bytes_por_linha(5), 4)
        self.assertEqual(len(conteudo), 70 + 4 * 2)
        _, _, linhas = bmp.ler(conteudo)
        self.assertEqual(linhas, [[3] * 5, [3] * 5])


class TelaProvisoriaTest(unittest.TestCase):
    def test_exemplo_gera_bmp_com_numero_branco_em_fundo_preto(self):
        with tempfile.TemporaryDirectory() as pasta:
            saida = Path(pasta) / "sleep.bmp"
            preview = Path(pasta) / "preview.png"
            self.assertEqual(main(["--dados", str(EXEMPLO), "--saida", str(saida), "--preview", str(preview)]), 0)
            conteudo = saida.read_bytes()
            self.assertEqual(len(conteudo), TAMANHO_ESPERADO)
            _, _, linhas = bmp.ler(conteudo)
            self.assertEqual(linhas[0][0], 0)
            self.assertEqual(linhas[799][479], 0)
            centro = [linhas[y][x] for y in range(320, 480) for x in range(40, 440)]
            self.assertGreater(centro.count(3), 500)
            with Image.open(preview) as png:
                self.assertEqual(png.size, (480, 800))
                self.assertTrue({cor for _, cor in png.getcolors()} <= set(bmp.NIVEIS))
                # O BMP lido de volta (como o Bitmap.cpp lê) é pixel a pixel o preview.
                # O Pillow não lê BMP de 2 bits, por isso a leitura é a nossa.
                lido = bytes(bmp.NIVEIS[i] for linha in linhas for i in linha)
                self.assertEqual(lido, png.convert("L").tobytes())

    def test_modelo_do_exemplo(self):
        leitura = modelo.carregar(EXEMPLO)
        self.assertEqual(leitura.paginas_lidas, 248)
        self.assertEqual(leitura.paginas_total, 397)
        self.assertEqual(len(leitura.paginas_por_dia), 29)
        self.assertEqual(tela.desenhar(leitura).size, (480, 800))


if __name__ == "__main__":
    unittest.main()
