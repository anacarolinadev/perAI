from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from perai import config
from perai.exportacao import resolver_pasta, salvar_pdf


class TestResolverPasta(unittest.TestCase):
    def test_data_usa_projeto(self) -> None:
        destino = resolver_pasta("data/relatorios")
        self.assertEqual(destino, (config.RAIZ / "data" / "relatorios").resolve())

    def test_nome_de_pasta_do_usuario_vai_para_home(self) -> None:
        destino = resolver_pasta("Downloads")
        self.assertEqual(destino, (Path.home() / "Downloads").resolve())

    def test_recusa_caminho_fora_do_usuario(self) -> None:
        with self.assertRaises(ValueError):
            resolver_pasta(str(Path.home().parent / "fora-do-usuario"))

    def test_aceita_caminho_absoluto_do_projeto(self) -> None:
        alvo = config.RAIZ / "data" / "relatorios"
        self.assertEqual(resolver_pasta(str(alvo)), alvo.resolve())


class TestSalvarPdf(unittest.TestCase):
    def test_grava_pdf_no_projeto(self) -> None:
        with TemporaryDirectory(dir=config.RAIZ / "data") as tmp:
            caminho = salvar_pdf("# Relatorio\n\nTeste de gravacao.", tmp, "caso-teste")
            self.assertTrue(caminho.exists())
            self.assertTrue(caminho.read_bytes().startswith(b"%PDF-1.4"))
            self.assertIn("caso-teste", caminho.name)


if __name__ == "__main__":
    unittest.main()
