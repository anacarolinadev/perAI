from __future__ import annotations

import unittest
from io import BytesIO

from pypdf import PdfWriter

from perai import config
from perai.pdf import extrair_texto_pdf


def _pdf_em_branco(paginas: int = 1) -> bytes:
    escritor = PdfWriter()
    for _ in range(paginas):
        escritor.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    escritor.write(buffer)
    return buffer.getvalue()


class TestExtracaoPDF(unittest.TestCase):
    def test_arquivo_invalido(self) -> None:
        with self.assertRaises(ValueError):
            extrair_texto_pdf(b"isto nao e um pdf", "relato.pdf")

    def test_pdf_sem_texto(self) -> None:
        with self.assertRaises(ValueError) as erro:
            extrair_texto_pdf(_pdf_em_branco(1), "escaneado.pdf")
        self.assertIn("sem texto", str(erro.exception))

    def test_arquivo_grande(self) -> None:
        conteudo = b"x" * (config.PDF_MAX_BYTES + 1)
        with self.assertRaises(ValueError) as erro:
            extrair_texto_pdf(conteudo, "grande.pdf")
        self.assertIn("MB", str(erro.exception))

    def test_paginas_demais(self) -> None:
        with self.assertRaises(ValueError) as erro:
            extrair_texto_pdf(_pdf_em_branco(config.PDF_MAX_PAGINAS + 1), "longo.pdf")
        self.assertIn("paginas", str(erro.exception))

    def test_arquivo_vazio(self) -> None:
        with self.assertRaises(ValueError):
            extrair_texto_pdf(b"", "vazio.pdf")


if __name__ == "__main__":
    unittest.main()
