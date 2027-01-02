"""Cliente da Sync e do Open-Meteo contra um servidor HTTP local com respostas no formato do docs/API.md."""

import contextlib
import io
import json
import tempfile
import threading
import time
import unittest
import urllib.parse
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from gerador import bmp, fontes, modelo
from gerador.__main__ import main

SP = ZoneInfo("America/Sao_Paulo")
AGORA = datetime(2026, 12, 29, 21, 30, tzinfo=SP)  # 30/12 00:30 em UTC: o "hoje" tem de ser 29
DOC = "25f8abb4f4f5594f02f361726814fea1"
TITULO, AUTOR, ARQUIVO = "Foundryside", "Robert Jackson Bennett", "Foundryside - Robert Jackson Bennett.epub"


def ts(ano, mes, dia, hora=12):
    return int(datetime(ano, mes, dia, hora, tzinfo=SP).timestamp())


def respostas_padrao():
    return {
        "/api/v1/progress": {"items": [{
            "document": DOC, "title": TITULO, "author": AUTOR, "filename": ARQUIVO,
            "percentage": 0.6247, "device": "CrossPoint", "timestamp": ts(2026, 12, 29), "page_count": 397,
        }], "next": None},
        f"/api/v1/stats/books/{DOC}/activity": {
            "document": DOC, "title": TITULO, "author": AUTOR,
            "started_at": ts(2026, 12, 8, 0), "last_at": ts(2026, 12, 29), "percentage": 0.6247,
            "finished_at": None, "completed": False, "page_count": 397, "pages_read": 248,
            "days": [{"day": "2026-12-29", "syncs": 2, "pages": 9, "seconds": 2040}],
        },
        "/api/v1/stats/overview": {"current_streak": 9, "today_seconds": 2063, "pages_read": 142177},
        "/api/v1/stats/activity": {"pages_total": 1923, "page_counts_pending": 0, "books": [
            {"document": DOC, "title": TITULO, "page_count": 397}], "days": [
            {"day": "2026-11-29", "pages": 7, "syncs": 1, "books": []},
            {"day": "2026-11-30", "pages": 40, "syncs": 1, "books": []},
            {"day": "2026-12-01", "pages": 6, "syncs": 1, "books": [{"document": DOC, "pages": 6}]},
            {"day": "2026-12-29", "pages": 9, "syncs": 2, "books": []},
        ]},
        "/v1/forecast": {"daily": {"time": ["2026-12-29"], "temperature_2m_min": [18.6],
                                   "temperature_2m_max": [29.4]}},
    }


class Servidor:
    """HTTP local: `respostas` por caminho; valor int = status de erro; `atraso` em segundos."""

    def __init__(self):
        self.respostas = respostas_padrao()
        self.atraso = {}
        self.pedidos = []
        dono = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                cabecalhos = {k.lower(): v for k, v in self.headers.items()}
                dono.pedidos.append((url.path, dict(urllib.parse.parse_qsl(url.query)), cabecalhos))
                time.sleep(dono.atraso.get(url.path, 0))
                resposta = dono.respostas.get(url.path, 404)
                if callable(resposta):
                    resposta = resposta()
                if isinstance(resposta, int):
                    corpo, status = json.dumps({"code": 2001, "message": "erro"}).encode(), resposta
                else:
                    corpo, status = json.dumps(resposta).encode(), 200
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(corpo)))
                    self.end_headers()
                    self.wfile.write(corpo)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def fechar(self):
        self.http.shutdown()
        self.http.server_close()

    def cfg(self, **mudancas):
        base = dict(usuario="leitor", chave="0123456789abcdef0123456789abcdef", sync_url=self.url,
                    open_meteo_url=self.url, timeout=2, espera_paginas=0)
        base.update(mudancas)
        return fontes.Config(**base)


class FontesTest(unittest.TestCase):
    def setUp(self):
        self.srv = Servidor()
        self.addCleanup(self.srv.fechar)

    def test_monta_o_modelo_com_os_numeros_da_sync_e_do_clima(self):
        dados = fontes.buscar(self.srv.cfg(), AGORA)
        self.assertEqual(dados["hoje"], "2026-12-29")
        self.assertEqual(dados["livro"], {"percentual": 62.47, "paginas_lidas": 248, "paginas_total": 397,
                                          "inicio": "2026-12-08"})
        self.assertEqual(dados["hoje_minutos"], 34)        # 2063 s
        self.assertEqual(dados["sequencia_dias"], 9)
        self.assertEqual(dados["dias"], {"2026-11-30": 40, "2026-12-01": 6, "2026-12-29": 9})  # 29/11 está fora da grade
        self.assertEqual(dados["clima"], {"cidade": "Franca", "min": 18.6, "max": 29.4})
        leitura = modelo.de_dict(dados)
        self.assertEqual(leitura.inicio, date(2026, 12, 8))

    def test_titulo_autor_e_arquivo_nao_chegam_ao_modelo(self):
        texto = json.dumps(fontes.buscar(self.srv.cfg(), AGORA), ensure_ascii=False)
        for proibido in (TITULO, AUTOR, ARQUIVO, "Bennett"):
            self.assertNotIn(proibido, texto)

    def test_estado_mostra_posicao_e_estatistica_sem_identificar_livro_nem_aparelho(self):
        # A posição sincronizada pode estar à frente da estatística que a imagem usa: as duas aparecem.
        self.srv.respostas["/api/v1/progress"]["items"][0]["percentage"] = 0.65
        cfg = self.srv.cfg()
        estado = fontes.estado(cfg, fontes.buscar(cfg, AGORA), AGORA)
        self.assertEqual(estado["gerado_em"], "2026-12-29T21:30:00-03:00")
        self.assertEqual(estado["posicao"], {"percentual": 65.0, "sincronizada_em": "2026-12-29T12:00:00-03:00"})
        self.assertEqual(estado["estatistica"], {"percentual": 62.47, "ultima_em": "2026-12-29T12:00:00-03:00"})
        self.assertEqual(estado["imagem"]["percentual"], 62.47)
        self.assertEqual(estado["imagem"]["hoje_paginas"], 9)
        self.assertEqual(estado["tempo"], {"sessoes": None, "segundos_hoje": 2063,
                                           "segundos_7_dias": None, "segundos_total": None})
        texto = json.dumps(estado, ensure_ascii=False)
        for proibido in (TITULO, AUTOR, ARQUIVO, DOC, "CrossPoint", cfg.usuario, cfg.chave):
            self.assertNotIn(proibido, texto)

    def test_livro_so_aberto_nao_toma_a_tela(self):
        novo = {"document": "novo", "percentage": 0.0198, "status": "reading", "timestamp": ts(2026, 12, 29, 20)}
        self.srv.respostas["/api/v1/progress"]["items"].insert(0, novo)
        self.srv.respostas["/api/v1/stats/books/novo/activity"] = {
            "percentage": 0.0198, "started_at": ts(2026, 12, 29), "page_count": None, "pages_read": None}
        dias = self.srv.respostas["/api/v1/stats/activity"]["days"]
        dias[-1]["books"] = [{"document": "novo", "from": 0.0198, "to": 0.0198}]
        cfg = self.srv.cfg()

        dados = fontes.buscar(cfg, AGORA)
        self.assertEqual(dados["livro"]["percentual"], 62.47)
        estado = fontes.estado(cfg, dados, AGORA)
        self.assertEqual(estado["posicao"]["percentual"], 62.47)
        self.assertEqual(estado["ultima_sincronizacao"], {
            "percentual": 1.98, "em": "2026-12-29T20:00:00-03:00", "e_o_livro_da_tela": False})

        dias[-1]["books"][0]["to"] = 0.035                 # leu de verdade: passa a ser o livro da tela
        self.assertEqual(fontes.buscar(cfg, AGORA)["livro"]["percentual"], 1.98)

    def test_escolha_do_livro(self):
        def item(doc, pct, status="reading"):
            return {"document": doc, "percentage": pct, "status": status}
        for itens, esperado in (
            ([item("a", 0.02)], "a"),                                       # só existe esse
            ([item("a", 0.02), item("b", 0.01)], "a"),                      # nenhum lido: o último
            ([item("a", 0.4), item("b", 0.6)], "a"),                        # trocou de livro de verdade
            ([item("a", 0.4, "paused"), item("b", 0.6)], "b"),
            ([item("a", 0.4, "dnf"), item("b", None), item("c", 0.2)], "c"),
        ):
            self.assertEqual(fontes.escolher_livro(itens, {})["document"], esperado, itens)

    def test_cabecalhos_e_tz(self):
        fontes.buscar(self.srv.cfg(), AGORA)
        sync = [p for p in self.srv.pedidos if p[0].startswith("/api/")]
        self.assertEqual(len(sync), 4)
        for caminho, parametros, cabecalhos in sync:
            self.assertEqual(cabecalhos["x-auth-user"], "leitor")
            self.assertEqual(cabecalhos["x-auth-key"], "0123456789abcdef0123456789abcdef")
            if caminho != "/api/v1/progress":
                self.assertEqual(parametros["tz"], "180")       # getTimezoneOffset() de São Paulo
        self.assertEqual(dict(sync[0][1]), {"limit": "20"})
        clima = [p for p in self.srv.pedidos if p[0] == "/v1/forecast"][0]
        self.assertNotIn("x-auth-key", clima[2])                 # a chave não vai para terceiros
        self.assertEqual(clima[1]["start_date"], "2026-12-29")
        self.assertEqual(clima[1]["timezone"], "America/Sao_Paulo")

    def test_livro_sem_page_count_usa_o_percentual(self):
        self.srv.respostas[f"/api/v1/stats/books/{DOC}/activity"].update(page_count=None, pages_read=None)
        dados = fontes.buscar(self.srv.cfg(), AGORA)
        self.assertEqual(dados["livro"]["paginas_total"], 0)
        self.assertEqual(dados["livro"]["paginas_lidas"], 0)
        self.assertEqual(dados["livro"]["percentual"], 62.47)

    def test_page_counts_pending_pergunta_de_novo(self):
        self.srv.respostas["/api/v1/stats/activity"]["page_counts_pending"] = 1
        completo = self.srv.respostas[f"/api/v1/stats/books/{DOC}/activity"]
        pendente = dict(completo, page_count=None, pages_read=None)
        fila = [pendente, completo]
        self.srv.respostas[f"/api/v1/stats/books/{DOC}/activity"] = lambda: fila.pop(0)
        dados = fontes.buscar(self.srv.cfg(), AGORA)
        self.assertEqual(dados["livro"]["paginas_total"], 397)
        self.assertEqual(sum(p[0].endswith("/activity") and "/books/" in p[0] for p in self.srv.pedidos), 2)

    def test_livro_sem_historia_cai_no_progresso(self):
        self.srv.respostas[f"/api/v1/stats/books/{DOC}/activity"] = 404
        dados = fontes.buscar(self.srv.cfg(), AGORA)
        self.assertEqual(dados["livro"], {"percentual": 62.47, "paginas_lidas": 248, "paginas_total": 397,
                                          "inicio": "2026-12-29"})

    def test_401_vira_erro_sem_vazar_a_chave(self):
        self.srv.respostas["/api/v1/progress"] = 401
        with self.assertRaises(fontes.ErroSync) as ctx:
            fontes.buscar(self.srv.cfg(), AGORA)
        self.assertIn("401", str(ctx.exception))
        self.assertNotIn("0123456789abcdef", str(ctx.exception))

    def test_erro_500_vira_erro(self):
        self.srv.respostas["/api/v1/stats/overview"] = 500
        with self.assertRaises(fontes.ErroSync):
            fontes.buscar(self.srv.cfg(), AGORA)

    def test_timeout_da_sync_vira_erro(self):
        self.srv.atraso["/api/v1/progress"] = 1.5
        with self.assertRaises(fontes.ErroSync):
            fontes.buscar(self.srv.cfg(timeout=0.3), AGORA)

    def test_conta_sem_livro_vira_erro(self):
        self.srv.respostas["/api/v1/progress"] = {"items": [], "next": None}
        with self.assertRaises(fontes.ErroSync):
            fontes.buscar(self.srv.cfg(), AGORA)

    def test_clima_com_falha_sai_sem_temperatura(self):
        for falha in (500, {"daily": {}}, {"daily": {"temperature_2m_min": [None], "temperature_2m_max": [30]}}):
            self.srv.respostas["/v1/forecast"] = falha
            self.assertEqual(fontes.buscar(self.srv.cfg(), AGORA)["clima"], {"cidade": "Franca"})

    def test_clima_com_timeout_sai_sem_temperatura(self):
        self.srv.atraso["/v1/forecast"] = 1.5
        self.assertEqual(fontes.buscar(self.srv.cfg(timeout=0.3), AGORA)["clima"], {"cidade": "Franca"})


class AmbienteTest(unittest.TestCase):
    def test_sem_secrets_nao_ha_config(self):
        self.assertIsNone(fontes.config_do_ambiente({}))
        self.assertIsNone(fontes.config_do_ambiente({"CROSSPOINT_SYNC_USER": "x", "CROSSPOINT_SYNC_KEY": " "}))

    def test_padroes_e_variaveis(self):
        cfg = fontes.config_do_ambiente({"CROSSPOINT_SYNC_USER": "u", "CROSSPOINT_SYNC_KEY": "k"})
        self.assertEqual((cfg.sync_url, cfg.cidade, cfg.latitude, cfg.longitude, cfg.fuso),
                         ("https://sync.crosspointreader.com", "Franca", "-20.5386", "-47.4008", "America/Sao_Paulo"))
        cfg = fontes.config_do_ambiente({"CROSSPOINT_SYNC_USER": "u", "CROSSPOINT_SYNC_KEY": "k",
                                         "SYNC_URL": "https://minha.sync/", "CIDADE": "Lisboa", "LATITUDE": "38.7",
                                         "LONGITUDE": "-9.1", "FUSO": "Europe/Lisbon"})
        self.assertEqual((cfg.sync_url, cfg.cidade, cfg.latitude, cfg.longitude, cfg.fuso),
                         ("https://minha.sync", "Lisboa", "38.7", "-9.1", "Europe/Lisbon"))


class CliTest(unittest.TestCase):
    def rodar(self, env):
        with tempfile.TemporaryDirectory() as pasta, mock.patch.dict("os.environ", env, clear=True):
            saida = Path(pasta) / "sleep.bmp"
            erro = io.StringIO()
            with contextlib.redirect_stderr(erro), contextlib.redirect_stdout(io.StringIO()):
                codigo = main(["--saida", str(saida)])
            return codigo, erro.getvalue(), saida.exists() and bmp.ler(saida.read_bytes())[:2]

    def test_sem_secrets_usa_o_exemplo_e_avisa(self):
        codigo, erro, imagem = self.rodar({})
        self.assertEqual(codigo, 0)
        self.assertIn("dados de exemplo", erro)
        self.assertEqual(imagem, (480, 800))

    def test_com_secrets_busca_na_sync(self):
        srv = Servidor()
        self.addCleanup(srv.fechar)
        env = {"CROSSPOINT_SYNC_USER": "leitor", "CROSSPOINT_SYNC_KEY": "k", "SYNC_URL": srv.url,
               "OPEN_METEO_URL": srv.url}
        codigo, erro, imagem = self.rodar(env)
        self.assertEqual(codigo, 0, erro)
        self.assertEqual(erro, "")                       # nem exemplo, nem clima indisponível
        self.assertEqual(imagem, (480, 800))
        self.assertTrue(any(p[0] == "/v1/forecast" for p in srv.pedidos))
        self.assertTrue(any(p[0] == "/api/v1/progress" for p in srv.pedidos))

    def test_falha_no_estado_nao_impede_a_imagem(self):
        srv = Servidor()
        self.addCleanup(srv.fechar)
        certo, vezes = srv.respostas["/api/v1/progress"], []

        def progresso():  # a 1ª chamada é da imagem; a 2ª, do estado
            vezes.append(1)
            return certo if len(vezes) == 1 else 502

        env = {"CROSSPOINT_SYNC_USER": "leitor", "CROSSPOINT_SYNC_KEY": "k", "SYNC_URL": srv.url,
               "OPEN_METEO_URL": srv.url}
        for resposta, existe in ((certo, True), (progresso, False)):
            srv.respostas["/api/v1/progress"] = resposta
            with tempfile.TemporaryDirectory() as pasta, mock.patch.dict("os.environ", env, clear=True), \
                    contextlib.redirect_stderr(io.StringIO()) as erro, contextlib.redirect_stdout(io.StringIO()):
                saida, estado = Path(pasta) / "sleep.bmp", Path(pasta) / "estado.json"
                self.assertEqual(main(["--saida", str(saida), "--estado", str(estado)]), 0)
                self.assertTrue(saida.exists())
                self.assertEqual(estado.exists(), existe)
            self.assertEqual("sem estado.json" in erro.getvalue(), not existe)

    def test_sync_com_falha_sai_com_erro_e_nao_grava(self):
        srv = Servidor()
        self.addCleanup(srv.fechar)
        srv.respostas["/api/v1/progress"] = 401
        env = {"CROSSPOINT_SYNC_USER": "leitor", "CROSSPOINT_SYNC_KEY": "segredo123", "SYNC_URL": srv.url}
        codigo, erro, imagem = self.rodar(env)
        self.assertEqual(codigo, 1)
        self.assertIn("401", erro)
        self.assertNotIn("segredo123", erro)
        self.assertFalse(imagem)


if __name__ == "__main__":
    unittest.main()
