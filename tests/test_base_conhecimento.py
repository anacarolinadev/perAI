from __future__ import annotations

import unittest

from perai import config
from perai.knowledge import BaseConhecimento, carregar_kb


@unittest.skipUnless(config.KB_PATH.exists(), "Base de conhecimento nao construida")
class TestBaseConhecimento(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.kb = BaseConhecimento(carregar_kb())

    def test_relatos_semelhantes(self) -> None:
        resultados = self.kb.relatos_semelhantes("exausto com metas do trabalho", k=3)
        self.assertEqual(len(resultados), 3)
        self.assertIn("rotulo", resultados[0])
        self.assertGreater(resultados[0]["score"], 0)

    def test_diferenciais(self) -> None:
        resultados = self.kb.diferenciais_semelhantes(
            "dificuldade de foco desde crianca em qualquer atividade", k=3
        )
        self.assertTrue(any("TDAH" in (r.get("condicao") or "") for r in resultados))

    def test_trechos_localizam_lgpd(self) -> None:
        trechos = self.kb.trechos_relevantes("consentimento dados sensiveis LGPD", k=3)
        self.assertTrue(any(t["id"] == "cfp_lgpd" for t in trechos))

    def test_criterios_cid11(self) -> None:
        criterios = self.kb.criterios()
        self.assertEqual(criterios["codigo"], "QD85")
        self.assertTrue(criterios["dimensoes"])


if __name__ == "__main__":
    unittest.main()
