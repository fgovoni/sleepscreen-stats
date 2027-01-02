import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from gerador import bmp, calculo, modelo, tela

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "dados.json"


def leitura(**mudancas):
    base = modelo.Leitura(
        hoje=date(2026, 12, 29), percentual=62.5, paginas_lidas=248, paginas_total=397,
        inicio=date(2026, 12, 8), hoje_minutos=34, sequencia_dias=9, cidade="Franca",
        temp_min=19, temp_max=29, instagram="exemplo",
    )
    return replace(base, **mudancas)


class PrevisaoTest(unittest.TestCase):
    def test_exemplo(self):
        p = calculo.previsao(leitura())
        self.assertEqual(p.dias_lendo, 22)             # 8 a 29 de dezembro, contando os dois
        self.assertAlmostEqual(p.ritmo, 248 / 22)      # 11,27 páginas por dia
        self.assertEqual(p.faltam_paginas, 149)
        self.assertEqual(p.faltam_dias, 14)            # 149 / 11,27 = 13,2 → 14
        self.assertEqual(p.termino, date(2027, 1, 12))
        self.assertAlmostEqual(p.fracao_paginas, 248 / 397)
        self.assertAlmostEqual(p.fracao_dias, 22 / 36)

    def test_livro_no_primeiro_dia(self):
        p = calculo.previsao(leitura(inicio=date(2026, 12, 29), paginas_lidas=20, paginas_total=200))
        self.assertEqual(p.dias_lendo, 1)
        self.assertEqual(p.ritmo, 20)
        self.assertEqual(p.faltam_dias, 9)
        self.assertEqual(p.termino, date(2027, 1, 7))
        self.assertAlmostEqual(p.fracao_dias, 0.1)

    def test_sem_ritmo_nao_inventa_previsao(self):
        p = calculo.previsao(leitura(inicio=date(2026, 12, 29), paginas_lidas=0, percentual=0))
        self.assertIsNone(p.ritmo)
        self.assertIsNone(p.faltam_dias)
        self.assertIsNone(p.termino)
        self.assertIsNone(p.fracao_dias)
        self.assertEqual(p.faltam_paginas, 397)
        self.assertEqual(p.fracao_paginas, 0)

    def test_livro_quase_no_fim(self):
        p = calculo.previsao(leitura(paginas_lidas=396, percentual=99.8))
        self.assertEqual(p.faltam_paginas, 1)
        self.assertEqual(p.faltam_dias, 1)
        self.assertEqual(calculo.percentual_inteiro(99.8), 99)

    def test_livro_terminado(self):
        p = calculo.previsao(leitura(paginas_lidas=397, percentual=100))
        self.assertEqual((p.faltam_paginas, p.faltam_dias, p.termino), (0, 0, date(2026, 12, 29)))
        self.assertEqual(p.fracao_dias, 1)
        self.assertEqual(p.fracao_paginas, 1)

    def test_sem_total_de_paginas_usa_percentual(self):
        p = calculo.previsao(leitura(paginas_total=0, paginas_lidas=0, percentual=40))
        self.assertAlmostEqual(p.fracao_paginas, 0.4)
        self.assertIsNone(p.faltam_dias)

    def test_inicio_no_futuro_conta_um_dia(self):
        self.assertEqual(calculo.previsao(leitura(inicio=date(2027, 1, 2))).dias_lendo, 1)


class FormatoTest(unittest.TestCase):
    def test_percentual_para_baixo_e_limitado(self):
        self.assertEqual([calculo.percentual_inteiro(v) for v in (62.5, 0.4, 99.99, 100, 104, -3)],
                         [62, 0, 99, 100, 100, 0])

    def test_datas(self):
        self.assertEqual(calculo.data_por_extenso(date(2026, 12, 29)), "terça, 29 de dezembro")
        self.assertEqual(calculo.data_por_extenso(date(2027, 3, 7)), "domingo, 7 de março")
        self.assertEqual(calculo.data_curta(date(2027, 1, 12)), "12 jan")

    def test_duracao(self):
        self.assertEqual([calculo.duracao(m) for m in (0, 34, 60, 125)], ["0 min", "34 min", "1h00", "2h05"])

    def test_lido_hoje(self):
        self.assertEqual([calculo.lido_hoje(m, p) for m, p in ((34, 9), (0, 12), (0, 0), (75, 0))],
                         ["34 min", "12 pág", "0 min", "1h15"])

    def test_plural(self):
        self.assertEqual(calculo.plural(1, "dia", "dias"), "1 dia")
        self.assertEqual(calculo.plural(0, "dia", "dias"), "0 dias")


class GradeTest(unittest.TestCase):
    def test_dezembro_de_2026_comeca_na_terca(self):
        grade = calculo.grade_do_mes(2026, 12)
        self.assertEqual(grade[0], (1, 0, 1))
        self.assertEqual(grade[-1], (31, 4, 3))
        self.assertEqual(calculo.linhas_do_mes(2026, 12), 5)

    def test_mes_que_comeca_no_domingo_ocupa_seis_linhas(self):
        grade = calculo.grade_do_mes(2026, 11)          # 1/11/2026 é domingo
        self.assertEqual(grade[0], (1, 0, 6))
        self.assertEqual(grade[1], (2, 1, 0))
        self.assertEqual(grade[-1], (30, 5, 0))
        self.assertEqual(calculo.linhas_do_mes(2026, 11), 6)

    def test_fevereiro(self):
        self.assertEqual(len(calculo.grade_do_mes(2027, 2)), 28)
        self.assertEqual(calculo.linhas_do_mes(2027, 2), 4)   # começa na segunda
        self.assertEqual(len(calculo.grade_do_mes(2028, 2)), 29)

    def test_grade_completa_com_os_meses_vizinhos(self):
        grade = calculo.grade_completa(2027, 1)          # 1/1/2027 é sexta; 31/1 é domingo
        self.assertEqual([d.day for d, _, _ in grade[:5]], [28, 29, 30, 31, 1])
        self.assertEqual(grade[4], (date(2027, 1, 1), 0, 4))
        self.assertEqual(grade[-1], (date(2027, 1, 31), 4, 6))
        self.assertEqual([d.day for d, _, _ in calculo.grade_completa(2026, 12)[-4:]], [31, 1, 2, 3])
        for ano, mes in ((2026, 11), (2027, 2), (2028, 2), (2026, 12)):
            datas = [d for d, _, _ in calculo.grade_completa(ano, mes)]
            self.assertEqual(len(datas), 7 * calculo.linhas_do_mes(ano, mes))
            self.assertEqual((datas[0].weekday(), datas[-1].weekday()), (0, 6))

    def test_calor(self):
        self.assertEqual([calculo.calor(p, 30) for p in (0, 1, 10, 11, 20, 21, 30)], [0, 1, 1, 2, 2, 3, 3])
        self.assertEqual(calculo.calor(5, 0), 0)


def pixels(imagem, caixa):
    return {cor for _, cor in imagem.crop(caixa).getcolors(256)}


class DesenhoTest(unittest.TestCase):
    def test_so_os_quatro_cinzas_depois_da_conversao(self):
        imagem = tela.desenhar(modelo.carregar(EXEMPLO, instagram="exemplo"))
        self.assertEqual(imagem.size, (480, 800))
        _, _, linhas = bmp.ler(bmp.codificar(imagem))
        self.assertEqual({i for linha in linhas for i in linha}, {0, 1, 2, 3})

    def test_cem_por_cento_cabe_na_largura(self):
        imagem = tela.desenhar(leitura(percentual=100, paginas_lidas=397))
        self.assertEqual(pixels(imagem, (457, 60, 480, 180)), {0})
        self.assertIn(255, pixels(imagem, (24, 60, 300, 180)))

    def test_mes_de_seis_linhas_nao_encosta_no_rodape(self):
        imagem = tela.desenhar(leitura(hoje=date(2026, 11, 30), inicio=date(2026, 11, 20)))
        self.assertIn(255, pixels(imagem, (24, 706, 456, 746)))   # última linha da grade (30, hoje)
        self.assertEqual(pixels(imagem, (0, 750, 480, 758)), {0})  # faixa livre antes do rodapé

    def test_sem_ritmo_sem_clima_sem_instagram(self):
        imagem = tela.desenhar(leitura(inicio=date(2026, 12, 29), paginas_lidas=0, percentual=0,
                                       temp_min=None, temp_max=None, instagram="", hoje_minutos=0,
                                       sequencia_dias=0))
        self.assertEqual(pixels(imagem, (0, 752, 480, 800)), {0})  # rodapé vazio sem @

    def test_cabecalho_longo_nao_se_sobrepoe(self):
        # A data e o clima ficam separados por uma coluna preta, mesmo com cidade comprida.
        for cidade in ("Franca", "São José dos Campos", "Santa Rita do Passa Quatro e arredores"):
            imagem = tela.desenhar(leitura(hoje=date(2026, 11, 30), cidade=cidade, temp_min=-12, temp_max=38))
            faixa = imagem.crop((0, 22, 480, 54))
            tinta = [faixa.crop((x, 0, x + 1, faixa.height)).getextrema() != (0, 0) for x in range(480)]
            self.assertFalse(any(tinta[:22]) or any(tinta[459:]), cidade)  # dentro das margens
            primeira, ultima = tinta.index(True), 479 - tinta[::-1].index(True)
            maior_vao, corrida = 0, 0
            for tem in tinta[primeira:ultima]:
                corrida = 0 if tem else corrida + 1
                maior_vao = max(maior_vao, corrida)
            self.assertGreaterEqual(maior_vao, 12, cidade)

    def test_livro_terminado_desenha(self):
        self.assertEqual(tela.desenhar(leitura(percentual=100, paginas_lidas=397)).size, (480, 800))

    def test_rodape_com_instagram(self):
        imagem = tela.desenhar(leitura(instagram="@exemplo"))
        self.assertIn(170, pixels(imagem, (0, 752, 480, 780)))

    def test_rodape_com_aparelho_e_instagram(self):
        # Aparelho à esquerda, @ à direita, com vão preto no meio; nome comprido encolhe ou é cortado.
        for nome in ("MC Livrinho", "O leitor de livros da família inteira na sala de casa"):
            imagem = tela.desenhar(leitura(dispositivo=nome))
            self.assertIn(255, pixels(imagem, (24, 758, 160, 790)), nome)
            self.assertIn(170, pixels(imagem, (380, 758, 456, 790)), nome)
            for borda in ((0, 758, 22, 800), (459, 758, 480, 800)):
                self.assertEqual(pixels(imagem, borda), {0}, nome)

    def test_aparelho_sem_instagram_fica_no_centro(self):
        imagem = tela.desenhar(leitura(dispositivo="MC Livrinho", instagram=""))
        self.assertIn(255, pixels(imagem, (200, 758, 280, 790)))
        self.assertEqual(pixels(imagem, (0, 758, 150, 800)), {0})

    def test_texto_longo_nos_cards_encolhe_sem_vazar(self):
        imagem = tela.desenhar(leitura(hoje_minutos=600, sequencia_dias=1234, paginas_lidas=396, inicio=date(2026, 12, 28)))
        # Os vãos de 10 px entre os três cards ficam pretos.
        largura = (432 - 20) / 3
        for i in (1, 2):
            x = round(24 + i * (largura + 10)) - 5
            self.assertEqual(pixels(imagem, (x - 2, 364, x + 2, 446)), {0})


if __name__ == "__main__":
    unittest.main()
