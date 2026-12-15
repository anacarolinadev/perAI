from __future__ import annotations

import unittest

from perai import instrumentos


class TestBAT(unittest.TestCase):
    def test_completo(self) -> None:
        respostas = {i: 4 for i in range(1, 24)}
        secundarias = {i: 3 for i in range(1, 11)}
        resultado = instrumentos.aplicar("bat", respostas, secundarias)
        self.assertEqual(resultado["modo"], "completa (23 itens)")
        self.assertEqual(resultado["total_media"], 4.0)
        self.assertEqual(resultado["total_faixa"], "muito elevado")
        self.assertEqual(set(resultado["escalas"]), {
            "exaustao", "distanciamento_mental", "declinio_cognitivo", "declinio_emocional"
        })
        self.assertTrue(resultado["faixas_descritivas"])

    def test_reduzida_usa_12_itens(self) -> None:
        estrelados = [1, 3, 4, 9, 11, 13, 14, 17, 18, 19, 20, 23]
        respostas = {i: 2 for i in estrelados}
        resultado = instrumentos.aplicar("bat", respostas, reduzida=True)
        self.assertEqual(resultado["modo"], "reduzida (12 itens)")
        self.assertEqual(sum(v["n_itens"] for v in resultado["escalas"].values()), 12)

    def test_faltando_respostas(self) -> None:
        with self.assertRaises(ValueError):
            instrumentos.aplicar("bat", {1: 3, 2: 4})

    def test_valor_fora_da_escala(self) -> None:
        respostas = {i: 9 for i in range(1, 24)}
        with self.assertRaises(ValueError):
            instrumentos.aplicar("bat", respostas)


class TestCBI(unittest.TestCase):
    def test_apuracao(self) -> None:
        respostas = {i: 50 for i in range(1, 19)}
        resultado = instrumentos.aplicar("cbi", respostas)
        self.assertEqual(resultado["escalas"]["burnout_pessoal"]["media"], 50.0)
        self.assertEqual(resultado["escalas"]["burnout_colegas"]["faixa"], "elevado")

    def test_valores_invalidos(self) -> None:
        respostas = {i: 30 for i in range(1, 19)}
        with self.assertRaises(ValueError):
            instrumentos.aplicar("cbi", respostas)


class TestSelecao(unittest.TestCase):
    def test_contexto_interpessoal_inclui_cbi(self) -> None:
        escolhas = instrumentos.selecionar(
            {"sinais": {"trabalho": ["colegas", "chefe"], "exaustao": ["exausto"]}}
        )
        ids = {e["id"] for e in escolhas}
        self.assertIn("bat", ids)
        self.assertIn("cbi", ids)

    def test_sem_trabalho_usa_bat_geral(self) -> None:
        escolhas = instrumentos.selecionar({"sinais": {"exaustao": ["exausto"]}})
        versoes = {e["versao"] for e in escolhas}
        self.assertIn("BAT-geral", versoes)

    def test_ecb_sem_itens_nao_apura(self) -> None:
        with self.assertRaises(ValueError):
            instrumentos.aplicar("ecb", {})


if __name__ == "__main__":
    unittest.main()
