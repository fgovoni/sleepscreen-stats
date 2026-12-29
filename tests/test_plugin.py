"""Checks the plugin folder against what the CrossPoint firmware reads.

References are to crosspoint-reader at 82bb8a3: src/util/PluginEvents.cpp,
src/util/PluginHttp.cpp, src/network/ProtectedPaths.h, docs/plugin-events.md
and docs/sd-plugins.md.
"""

import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "plugin" / "sleepscreen-stats"

# PluginEvents.cpp EVENT_NAMES
EVENTOS = {"reader.open", "reader.exit", "reader.session", "book.downloaded", "sleep.enter", "reader.end"}
# ProtectedPaths.h SENSITIVE_FILES
SENSIVEIS = ("/.crosspoint/wifi.json", "/.crosspoint/opds.json", "/.crosspoint/koreader.json")
# Variables a sleep.enter handler can use (plugin-events.md, "Substitution variables")
VARIAVEIS_EVENTO = {"ts", "id", "book", "percent", "end_percent"}
TEMPLATE = re.compile(r"\{([a-z]+)\.([A-Za-z0-9_]+)\}|\{token\}")


def ler_json(nome):
    return json.loads((PASTA / nome).read_text(encoding="utf-8"))


def resolver(modelo, config, ts):
    """Same order as drainSubstituted(): {cfg.*} first, then {event.ts}."""
    for chave, valor in config.items():
        modelo = modelo.replace("{cfg." + chave + "}", str(valor))
    return modelo.replace("{event.ts}", str(ts))


def caminho_de_plugin(p):
    """ProtectedPaths.h isPluginPath(): absolute, no '..', not a credential store."""
    return len(p) > 1 and p.startswith("/") and ".." not in p and not any(
        p.lower().startswith(s) for s in SENSIVEIS
    )


class PastaTest(unittest.TestCase):
    def test_nome_e_caminho_cabem_na_tabela_de_eventos(self):
        # Subscriber::name[24] e dir[64]; o firmware recusa >= sizeof.
        nome = PASTA.name.encode()
        self.assertEqual(PASTA.name, "sleepscreen-stats")
        self.assertLessEqual(len(nome), 23)
        for raiz in ("/plugins", "/.plugins", "/.crosspoint/plugins"):
            self.assertLessEqual(len(f"{raiz}/{PASTA.name}".encode()), 63, raiz)

    def test_arquivos_esperados_e_tamanhos(self):
        nomes = sorted(p.name for p in PASTA.iterdir())
        self.assertEqual(nomes, ["README.md", "config.json", "device.json", "manifest.json"])
        self.assertLessEqual((PASTA / "device.json").stat().st_size, 8 * 1024)  # MAX_MANIFEST_SIZE
        self.assertLessEqual((PASTA / "manifest.json").stat().st_size, 8 * 1024)
        self.assertLessEqual((PASTA / "config.json").stat().st_size, 2 * 1024)  # MAX_TOKEN_FILE_SIZE
        self.assertLessEqual((PASTA / "README.md").stat().st_size, 16 * 1024)  # README no aparelho

    def test_readme_em_texto_simples(self):
        texto = (PASTA / "README.md").read_text(encoding="utf-8")
        self.assertTrue(texto.isascii())
        self.assertNotIn("```", texto)
        self.assertNotRegex(texto, r"(?m)^#")
        self.assertTrue(all(len(linha) <= 80 for linha in texto.splitlines()))


class ManifestosTest(unittest.TestCase):
    def setUp(self):
        self.manifest = ler_json("manifest.json")
        self.device = ler_json("device.json")
        self.config = ler_json("config.json")

    def test_titulo_descricao_e_versao(self):
        for doc in (self.manifest, self.device):
            self.assertEqual(doc["title"], "Sleepscreen Stats")
            self.assertIsInstance(doc["description"], str)
            self.assertLessEqual(len(doc["description"]), 40)  # uma linha na lista do aparelho
            self.assertRegex(doc["version"], r"^\d+\.\d+\.\d+$")  # parseVersion
        self.assertEqual(self.manifest["version"], self.device["version"])

    def test_plugin_de_eventos_sem_catalogo(self):
        self.assertNotIn("browse", self.device)
        self.assertNotIn("token", self.device)
        self.assertNotIn("auth", self.device)
        self.assertEqual(set(self.device["events"]), {"sleep.enter"})
        self.assertTrue(set(self.device["events"]) <= EVENTOS)

    def test_handler_de_download_para_sleep_bmp(self):
        h = self.device["events"]["sleep.enter"]
        self.assertNotIn("request", h)
        self.assertNotIn("require_meta", h)  # senao fora do leitor nada seria baixado
        dl = h["download"]
        self.assertEqual(dl.get("method", "GET"), "GET")
        self.assertEqual(dl["dest"], "/sleep.bmp")
        self.assertTrue(caminho_de_plugin(dl["dest"]))
        self.assertIsInstance(h["toast"], str)
        self.assertLessEqual(len(h["toast"]), 30)

    def test_config_plano_e_no_proprio_diretorio(self):
        self.assertEqual(self.device["config"], {"file": "config.json"})
        self.assertTrue(all(isinstance(v, str) for v in self.config.values()))

    def test_templates_usam_so_variaveis_que_existem(self):
        dl = self.device["events"]["sleep.enter"]["download"]
        for campo in (dl["url"], dl["dest"], self.device["events"]["sleep.enter"]["toast"]):
            for m in TEMPLATE.finditer(campo):
                self.assertIsNotNone(m.group(1), "{token} sem secao token")
                if m.group(1) == "cfg":
                    self.assertIn(m.group(2), self.config)
                else:
                    self.assertEqual(m.group(1), "event")
                    self.assertIn(m.group(2), VARIAVEIS_EVENTO)

    def test_url_resolvida_aponta_para_o_pages(self):
        url = resolver(self.device["events"]["sleep.enter"]["download"]["url"], self.config, 1767052800)
        self.assertNotIn("{", url)
        partes = urlsplit(url)
        self.assertEqual(partes.scheme, "https")
        self.assertRegex(partes.netloc, r"^[a-z0-9-]+\.github\.io$")
        self.assertEqual(partes.path, "/sleepscreen-stats/sleep.bmp")
        self.assertEqual(partes.query, "t=1767052800")  # fura o cache do Pages a cada sono
        self.assertEqual(url, "https://fgovoni.github.io/sleepscreen-stats/sleep.bmp?t=1767052800")

    def test_relogio_nunca_acertado_continua_valido(self):
        url = resolver(self.device["events"]["sleep.enter"]["download"]["url"], self.config, 0)
        self.assertTrue(url.endswith("/sleep.bmp?t=0"))

    def test_bmp_cabe_no_limite_do_download(self):
        from tests.test_bmp import TAMANHO_ESPERADO

        self.assertLess(TAMANHO_ESPERADO, 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
