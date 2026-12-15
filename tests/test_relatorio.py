from __future__ import annotations

import unittest

from perai.relatorio import nome_arquivo


class TestNomeArquivo(unittest.TestCase):
    def test_markdown(self) -> None:
        nome = nome_arquivo("caso-abc123", "md")
        self.assertTrue(nome.startswith("perai-relatorio-caso-abc123-"))
        self.assertTrue(nome.endswith(".md"))

    def test_json(self) -> None:
        nome = nome_arquivo("caso-abc123", "json")
        self.assertTrue(nome.endswith(".json"))

    def test_sanitiza_caracteres_inseguros(self) -> None:
        nome = nome_arquivo("caso/../ameaça", "md")
        self.assertNotIn("/", nome)
        self.assertNotIn("..", nome)
        self.assertNotIn(" ", nome)

    def test_formato_invalido(self) -> None:
        with self.assertRaises(ValueError):
            nome_arquivo("caso-1", "xlsx")

    def test_pdf(self) -> None:
        nome = nome_arquivo("caso-abc123", "pdf")
        self.assertTrue(nome.endswith(".pdf"))


if __name__ == "__main__":
    unittest.main()
