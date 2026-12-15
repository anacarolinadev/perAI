from __future__ import annotations

import unittest
from io import BytesIO

from pypdf import PdfReader

from perai.pdf_relatorio import gerar_pdf_relatorio

RELATORIO = """# Relatorio final - perAI

> Ferramenta de apoio a decisao: os resultados gerados por IA nao substituem sua analise.

## 1. Dados do atendimento

- Codigo do paciente: **PAC-0001**
- Codigo do Psicologo(a): **PSI-0001**

## 2. Sintese

- Suspeita de burnout: **sim**

## 5. Testes psicologicos aplicados

| Instrumento | Escala | Media | Faixa |
| --- | --- | ---: | --- |
| BAT | Exaustao | 4.0 | muito elevado |
"""


class TestPDFRelatorio(unittest.TestCase):
    def test_gera_pdf_valido(self) -> None:
        pdf = gerar_pdf_relatorio(RELATORIO)
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        self.assertGreater(len(pdf), 1000)

    def test_pypdf_le_paginas_e_texto(self) -> None:
        leitor = PdfReader(BytesIO(gerar_pdf_relatorio(RELATORIO)))
        self.assertGreaterEqual(len(leitor.pages), 1)
        texto = "\n".join(pagina.extract_text() or "" for pagina in leitor.pages)
        self.assertIn("Relatorio final", texto)
        self.assertIn("PAC-0001", texto)

    def test_paginacao(self) -> None:
        longo = "\n".join(f"- Item {i}: " + "texto " * 20 for i in range(200))
        leitor = PdfReader(BytesIO(gerar_pdf_relatorio(longo)))
        self.assertGreater(len(leitor.pages), 1)

    def test_texto_vazio_nao_quebra(self) -> None:
        pdf = gerar_pdf_relatorio("")
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))


if __name__ == "__main__":
    unittest.main()
