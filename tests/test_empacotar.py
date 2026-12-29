"""The release zip: folder layout, config.json pointing at the fork, reproducible."""

import io
import json
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from scripts import empacotar_plugin as ep

ARQUIVOS = ["README.md", "config.json", "device.json", "manifest.json"]


class UrlTest(unittest.TestCase):
    def test_repositorio_comum(self):
        self.assertEqual(ep.url_do_pages("fgovoni/sleepscreen-stats"),
                         "https://fgovoni.github.io/sleepscreen-stats/sleep.bmp")

    def test_dono_em_minusculas_e_nome_como_esta(self):
        self.assertEqual(ep.url_do_pages("Maria-Le/x"), "https://maria-le.github.io/x/sleep.bmp")
        self.assertEqual(ep.url_do_pages("Ana/Meu.Fork"), "https://ana.github.io/Meu.Fork/sleep.bmp")

    def test_repositorio_do_usuario_fica_na_raiz(self):
        self.assertEqual(ep.url_do_pages("Ana/ana.github.io"), "https://ana.github.io/sleep.bmp")

    def test_repositorio_invalido(self):
        for ruim in (None, "", "sem-barra", "a/b/c", "a/b c", "../x"):
            with self.assertRaises(ValueError, msg=ruim):
                ep.url_do_pages(ruim)


class ZipTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.zip = Path(self.tmp.name) / "sub" / "plugin.zip"

    def test_pasta_pronta_para_plugins(self):
        versao = ep.empacotar(self.zip, "https://ana.github.io/fork/sleep.bmp")
        with zipfile.ZipFile(self.zip) as zf:
            self.assertEqual(zf.namelist(), [f"sleepscreen-stats/{n}" for n in ARQUIVOS])
            config = json.loads(zf.read("sleepscreen-stats/config.json"))
            self.assertEqual(config, {"image_url": "https://ana.github.io/fork/sleep.bmp"})
            for nome in ("README.md", "device.json", "manifest.json"):
                self.assertEqual(zf.read(f"sleepscreen-stats/{nome}"), (ep.PASTA / nome).read_bytes())
        manifest = json.loads((ep.PASTA / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(versao, manifest["version"])

    def test_config_do_zip_cabe_no_limite(self):
        ep.empacotar(self.zip, "https://ana.github.io/fork/sleep.bmp")
        with zipfile.ZipFile(self.zip) as zf:
            self.assertLessEqual(len(zf.read("sleepscreen-stats/config.json")), 2 * 1024)

    def test_mesmo_conteudo_mesmo_zip(self):
        outro = Path(self.tmp.name) / "outro.zip"
        ep.empacotar(self.zip, "https://a.github.io/b/sleep.bmp")
        ep.empacotar(outro, "https://a.github.io/b/sleep.bmp")
        self.assertEqual(self.zip.read_bytes(), outro.read_bytes())

    def test_nao_altera_o_config_do_repositorio(self):
        antes = (ep.PASTA / "config.json").read_bytes()
        ep.empacotar(self.zip, "https://ana.github.io/fork/sleep.bmp")
        self.assertEqual((ep.PASTA / "config.json").read_bytes(), antes)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.zip = str(Path(self.tmp.name) / "p.zip")
        self.saida_gh = Path(self.tmp.name) / "github_output"
        self.env = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(self.env)))

    def test_le_github_repository_e_escreve_github_output(self):
        os.environ["GITHUB_REPOSITORY"] = "Ana/sleepscreen-stats"
        os.environ["GITHUB_OUTPUT"] = str(self.saida_gh)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(ep.main(["--saida", self.zip]), 0)
        with zipfile.ZipFile(self.zip) as zf:
            config = json.loads(zf.read("sleepscreen-stats/config.json"))
        self.assertEqual(config["image_url"], "https://ana.github.io/sleepscreen-stats/sleep.bmp")
        linhas = self.saida_gh.read_text(encoding="utf-8").splitlines()
        self.assertRegex(linhas[0], r"^versao=\d+\.\d+\.\d+$")
        self.assertEqual(linhas[1:], [f"zip={self.zip}",
                                      "url=https://ana.github.io/sleepscreen-stats/sleep.bmp"])

    def test_sem_repositorio_falha_sem_zip(self):
        os.environ.pop("GITHUB_REPOSITORY", None)
        os.environ.pop("GITHUB_OUTPUT", None)
        erro = io.StringIO()
        with redirect_stderr(erro):
            self.assertEqual(ep.main(["--saida", self.zip]), 1)
        self.assertIn("repositorio invalido", erro.getvalue())
        self.assertFalse(Path(self.zip).exists())


if __name__ == "__main__":
    unittest.main()
