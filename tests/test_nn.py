from __future__ import annotations

import unittest

import numpy as np

from perai import nn


class TestMetricas(unittest.TestCase):
    def test_metricas_basicas(self) -> None:
        y_true = np.array([0, 0, 1, 2, 2])
        y_pred = np.array([0, 1, 1, 2, 1])
        resultado = nn.metricas(y_true, y_pred)
        self.assertAlmostEqual(resultado["acuracia"], 0.6)
        self.assertIn("sim", resultado["por_classe"])
        self.assertEqual(resultado["matriz_confusao"][0][0], 1)

    def test_matriz_tem_tres_classes(self) -> None:
        resultado = nn.metricas(np.array([0]), np.array([0]))
        self.assertEqual(len(resultado["matriz_confusao"]), 3)
        self.assertEqual(len(resultado["matriz_confusao"][0]), 3)


class TestTreino(unittest.TestCase):
    def test_aprende_padrao_separavel(self) -> None:
        rng = np.random.default_rng(0)
        x = rng.normal(size=(90, 8))
        y = np.array([0] * 30 + [1] * 30 + [2] * 30)
        x[y == 0, 0] += 3.0
        x[y == 1, 1] += 3.0
        x[y == 2, 2] += 3.0
        modelo, historico = nn.treinar(x[:70], y[:70], x[70:], y[70:], epochs=60, paciencia=20)
        acuracia = float((modelo.proba(x[70:]).argmax(axis=1) == y[70:]).mean())
        self.assertGreater(acuracia, 0.85)
        self.assertIn("melhor_epoca", historico)

    def test_salvar_e_carregar(self) -> None:
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from perai.texto import VetorizadorHashing

        vetorizador = VetorizadorHashing(dim=32)
        vetorizador.ajustar_idf(["exausto no trabalho", "cinico com a equipe", "dormi bem"])
        pacote = nn.ModeloTriagem(vetorizador)
        pacote.mlp = nn.MLP(dim=32, ocultas=(8,))
        pacote.versao = "teste"
        with TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "modelo.json"
            pacote.salvar(caminho)
            carregado = nn.ModeloTriagem.carregar(caminho)
            self.assertEqual(carregado.versao, "teste")
            self.assertEqual(carregado.mlp.dim, 32)
            previsao = carregado.prever("exausto no trabalho")
            self.assertIn(previsao["rotulo"], {"sim", "nao", "ambiguo"})


if __name__ == "__main__":
    unittest.main()
