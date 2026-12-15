from __future__ import annotations

import unittest
from tempfile import TemporaryDirectory

from perai.auth import (
    CodigoJaExiste,
    Credenciais,
    Limitador,
    Sessoes,
    hash_senha,
)


class TestCredenciais(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self.cred = Credenciais(f"{self._tmp.name}/psicologos.json")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_registrar_e_autenticar(self) -> None:
        self.cred.registrar("PSI-0001", "senha-segura-123")
        self.assertTrue(self.cred.existe("PSI-0001"))
        self.assertTrue(self.cred.autenticar("PSI-0001", "senha-segura-123"))
        self.assertFalse(self.cred.autenticar("PSI-0001", "senha-errada"))
        self.assertFalse(self.cred.autenticar("PSI-9999", "senha-segura-123"))
        self.assertEqual(self.cred.total(), 1)

    def test_nao_guarda_senha_em_texto_puro(self) -> None:
        self.cred.registrar("PSI-0002", "minha-senha-123")
        with open(f"{self._tmp.name}/psicologos.json", encoding="utf-8") as fh:
            conteudo = fh.read()
        self.assertNotIn("minha-senha-123", conteudo)
        self.assertIn("salt", conteudo)
        self.assertIn("hash", conteudo)

    def test_salt_diferente_para_mesma_senha(self) -> None:
        self.cred.registrar("PSI-0003", "mesma-senha-123")
        self.cred.registrar("PSI-0004", "mesma-senha-123")
        import json

        with open(f"{self._tmp.name}/psicologos.json", encoding="utf-8") as fh:
            dados = json.loads(fh.read())
        self.assertNotEqual(dados["psicologos"]["PSI-0003"]["salt"], dados["psicologos"]["PSI-0004"]["salt"])
        self.assertNotEqual(dados["psicologos"]["PSI-0003"]["hash"], dados["psicologos"]["PSI-0004"]["hash"])

    def test_codigo_duplicado(self) -> None:
        self.cred.registrar("PSI-0005", "senha-segura-123")
        with self.assertRaises(CodigoJaExiste):
            self.cred.registrar("PSI-0005", "outra-senha-123")

    def test_senha_curta(self) -> None:
        with self.assertRaises(ValueError):
            self.cred.registrar("PSI-0006", "curta")

    def test_codigo_invalido(self) -> None:
        with self.assertRaises(ValueError):
            self.cred.registrar("com espaco", "senha-segura-123")
        with self.assertRaises(ValueError):
            self.cred.registrar("123.456.789-01", "senha-segura-123")

    def test_hash_senha_deterministico(self) -> None:
        salt = b"0123456789abcdef"
        self.assertEqual(hash_senha("abc", salt), hash_senha("abc", salt))
        self.assertNotEqual(hash_senha("abc", salt), hash_senha("abd", salt))


class TestSessoes(unittest.TestCase):
    def test_criar_obter_encerrar(self) -> None:
        sessoes = Sessoes(ttl_horas=1)
        token = sessoes.criar("PSI-0001")
        self.assertEqual(sessoes.obter(token), "PSI-0001")
        sessoes.encerrar(token)
        self.assertIsNone(sessoes.obter(token))

    def test_token_invalido(self) -> None:
        self.assertIsNone(Sessoes().obter("nao-existe"))
        self.assertIsNone(Sessoes().obter(None))

    def test_expiracao(self) -> None:
        sessoes = Sessoes(ttl_horas=1)
        sessoes.ttl = -1
        token = sessoes.criar("PSI-0001")
        self.assertIsNone(sessoes.obter(token))


class TestLimitador(unittest.TestCase):
    def test_bloqueia_apos_limite(self) -> None:
        limitador = Limitador(max_tentativas=2, janela_s=60)
        self.assertFalse(limitador.bloqueado("PSI-0001"))
        limitador.falha("PSI-0001")
        self.assertFalse(limitador.bloqueado("PSI-0001"))
        limitador.falha("PSI-0001")
        self.assertTrue(limitador.bloqueado("PSI-0001"))

    def test_limpar(self) -> None:
        limitador = Limitador(max_tentativas=1, janela_s=60)
        limitador.falha("PSI-0001")
        self.assertTrue(limitador.bloqueado("PSI-0001"))
        limitador.limpar("PSI-0001")
        self.assertFalse(limitador.bloqueado("PSI-0001"))


if __name__ == "__main__":
    unittest.main()
