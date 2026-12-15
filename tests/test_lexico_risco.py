from __future__ import annotations

import unittest

from perai.lexico import detectar_dependencia, detectar_risco, detectar_sinais
from perai.risco import avaliar_risco


class TestLexico(unittest.TestCase):
    def test_sinais_de_burnout(self) -> None:
        sinais = detectar_sinais("No trabalho me sinto exausto e cinico com os colegas.")
        self.assertIn("exausto", sinais["exaustao"])
        self.assertIn("cinico", sinais["distanciamento"])
        self.assertIn("trabalho", sinais["trabalho"])

    def test_risco_alto(self) -> None:
        achado = detectar_risco("Nao quero mais viver, tenho um plano e vou me matar.")
        self.assertEqual(achado["nivel"], "alto")

    def test_risco_ausente(self) -> None:
        achado = detectar_risco("Dormi bem e estou animado com o projeto.")
        self.assertEqual(achado["nivel"], "nenhum")

    def test_dependencia_alcool(self) -> None:
        achado = detectar_dependencia(
            "Bebo todos os dias, aumentei a dose e nao consigo parar."
        )
        self.assertTrue(achado["flag"])
        self.assertIn("alcool", achado["substancias"])

    def test_dependencia_jogos(self) -> None:
        achado = detectar_dependencia(
            "Aposto todo dia, perdi o controle e ja menti para a familia sobre o jogo."
        )
        self.assertTrue(achado["flag"])
        self.assertIn("jogos", achado["substancias"])

    def test_sem_dependencia(self) -> None:
        achado = detectar_dependencia("Bebi uma cerveja no fim de semana com amigos.")
        self.assertFalse(achado["flag"])


class TestAvaliacaoRisco(unittest.TestCase):
    def test_risco_alto_gera_urgencia(self) -> None:
        resultado = avaliar_risco("Quero morrer, ja tenho o metodo e vou me despedir.")
        self.assertEqual(resultado["nivel"], "alto")
        self.assertTrue(resultado["urgencia"])
        self.assertIn("CVV", resultado["encaminhamento"])

    def test_risco_nenhum_sem_sinais(self) -> None:
        resultado = avaliar_risco("Trabalho tranquilo, dormindo bem e praticando esporte.")
        self.assertEqual(resultado["nivel"], "nenhum")
        self.assertFalse(resultado["urgencia"])


if __name__ == "__main__":
    unittest.main()
