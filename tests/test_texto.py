from __future__ import annotations

import unittest

import numpy as np

from perai.texto import VetorizadorHashing, detectar_identificadores, normalizar, ngramas, tokens


class TestNormalizacao(unittest.TestCase):
    def test_remove_acentos_e_caixa(self) -> None:
        self.assertEqual(normalizar("Exaustão EMOCIONAL"), "exaustao emocional")

    def test_ngramas_incluem_bigramas(self) -> None:
        gramas = ngramas("exausto no trabalho")
        self.assertIn("exausto", gramas)
        self.assertIn("exausto_no", gramas)

    def test_tokens_descartam_pontuacao(self) -> None:
        self.assertEqual(tokens("Nao aguento mais, chefe!"), ["nao", "aguento", "mais", "chefe"])


class TestIdentificadores(unittest.TestCase):
    def test_detecta_cpf_cnpj_cartao(self) -> None:
        self.assertIn("CPF", detectar_identificadores("CPF 123.456.789-01"))
        self.assertIn("CNPJ", detectar_identificadores("CNPJ 12.345.678/0001-99"))
        self.assertIn("cartao", detectar_identificadores("cartao 4111 1111 1111 1111"))

    def test_detecta_contato(self) -> None:
        achados = detectar_identificadores("tel (61) 99999-8888, email maria@exemplo.com")
        self.assertIn("telefone", achados)
        self.assertIn("e-mail", achados)

    def test_detecta_url_e_arroba(self) -> None:
        achados = detectar_identificadores("perfil @maria.silva em https://exemplo.com")
        self.assertIn("rede social (@)", achados)
        self.assertIn("URL", achados)

    def test_texto_clinico_sem_identificadores(self) -> None:
        self.assertEqual(detectar_identificadores("Estou exausto com o trabalho."), [])


class TestVetorizador(unittest.TestCase):
    def test_dimensao_e_normalizacao(self) -> None:
        vetorizador = VetorizadorHashing(dim=128)
        vetorizador.ajustar_idf(["exausto no trabalho", "cinico com a equipe"])
        matriz = vetorizador.transformar(["exausto no trabalho", "outro texto qualquer"])
        self.assertEqual(matriz.shape, (2, 128))
        for linha in matriz:
            self.assertAlmostEqual(float(np.linalg.norm(linha)), 1.0, places=5)

    def test_texto_vazio_nao_quebra(self) -> None:
        vetorizador = VetorizadorHashing(dim=32)
        vetorizador.ajustar_idf(["a b c"])
        vetor = vetorizador.transformar_um("")
        self.assertEqual(float(vetor.sum()), 0.0)


if __name__ == "__main__":
    unittest.main()
