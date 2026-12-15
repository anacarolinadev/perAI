from __future__ import annotations

import unittest

from perai.privacidade import LIMITE_RELATO, validar_codigo, validar_relato


class TestValidarCodigo(unittest.TestCase):
    def test_aceita_codigos_pseudonimos(self) -> None:
        self.assertEqual(validar_codigo("codigo_paciente", "PAC-0001"), "PAC-0001")
        self.assertEqual(validar_codigo("codigo_psicologo", "psi_2026.a"), "psi_2026.a")
        self.assertEqual(validar_codigo("codigo_paciente", "A1B2C3"), "A1B2C3")

    def test_recusa_vazio(self) -> None:
        with self.assertRaises(ValueError):
            validar_codigo("codigo_paciente", "")

    def test_recusa_espacos_e_curto(self) -> None:
        with self.assertRaises(ValueError):
            validar_codigo("codigo_paciente", "PAC 0001")
        with self.assertRaises(ValueError):
            validar_codigo("codigo_paciente", "ab")

    def test_recusa_identificador_como_codigo(self) -> None:
        with self.assertRaises(ValueError) as erro:
            validar_codigo("codigo_paciente", "123.456.789-01")
        self.assertIn("CPF", str(erro.exception))
        with self.assertRaises(ValueError):
            validar_codigo("codigo_psicologo", "maria@exemplo.com")

    def test_recusa_crp_no_codigo(self) -> None:
        with self.assertRaises(ValueError) as erro:
            validar_codigo("codigo_psicologo", "CRP-06/12345")
        self.assertIn("CRP", str(erro.exception))
        with self.assertRaises(ValueError) as erro:
            validar_codigo("codigo_psicologo", "06/123456")
        self.assertIn("CRP", str(erro.exception))

    def test_permite_data_mes_ano_no_codigo(self) -> None:
        self.assertEqual(validar_codigo("codigo_paciente", "PAC-06-2024"), "PAC-06-2024")


class TestValidarRelato(unittest.TestCase):
    def test_aceita_relato_clinico(self) -> None:
        texto = "No trabalho me sinto exausto e cinico, com metas impossiveis."
        self.assertEqual(validar_relato(texto, 1), texto)

    def test_recusa_curto(self) -> None:
        with self.assertRaises(ValueError):
            validar_relato("exausto", 1)

    def test_recusa_longo(self) -> None:
        with self.assertRaises(ValueError) as erro:
            validar_relato("a" * (LIMITE_RELATO + 1), 2)
        self.assertIn("excede", str(erro.exception))

    def test_recusa_cpf(self) -> None:
        with self.assertRaises(ValueError) as erro:
            validar_relato("Meu CPF e 123.456.789-01 e estou exausto.", 1)
        self.assertIn("CPF", str(erro.exception))
        self.assertIn("nao coleta", str(erro.exception))

    def test_recusa_telefone_email_url(self) -> None:
        for texto in (
            "Estou exausto, meu telefone e (61) 99999-8888 para contato.",
            "Estou exausto, escreva para maria@exemplo.com.",
            "Estou exausto, veja https://exemplo.com/caso.",
        ):
            with self.assertRaises(ValueError):
                validar_relato(texto, 1)

    def test_recusa_crp_no_relato(self) -> None:
        with self.assertRaises(ValueError) as erro:
            validar_relato("Atendimento conduzido pela psicologa CRP 06/12345.", 1)
        self.assertIn("CRP", str(erro.exception))

    def test_permite_data_mes_ano_no_relato(self) -> None:
        texto = "Estou exausto no trabalho desde 06/2024, sem melhora."
        self.assertEqual(validar_relato(texto, 1), texto)


if __name__ == "__main__":
    unittest.main()
