from __future__ import annotations

import unittest

from perai import config


@unittest.skipUnless(
    config.MODELO_PATH.exists() and config.KB_PATH.exists(),
    "Modelo ou base de conhecimento ausentes",
)
class TestFluxoCompleto(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from tempfile import TemporaryDirectory

        from perai.agentes import Orquestrador
        from perai.knowledge import BaseConhecimento, carregar_kb
        from perai.llm import ClienteLLM
        from perai.nn import ModeloTriagem
        from perai.storage import Armazenamento

        cls._tmp = TemporaryDirectory()
        cls.modelo = ModeloTriagem.carregar(config.MODELO_PATH)
        cls.kb = BaseConhecimento(carregar_kb())
        cls.orq = Orquestrador(
            cls.modelo,
            cls.kb,
            Armazenamento(cls._tmp.name, f"{cls._tmp.name}/auditoria.jsonl"),
            cliente_llm=ClienteLLM(provedor="offline"),
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def _abrir(self, relatos: list[str], paciente: str = "PAC-0001", psicologo: str = "PSI-0001"):
        return self.orq.abrir_caso(
            relatos,
            consentimento=True,
            codigo_paciente=paciente,
            codigo_psicologo=psicologo,
        )

    def test_burnout_ocupacional_prossegue(self) -> None:
        caso = self._abrir(
            [
                "Faz meses que chego ao trabalho exausto, cinico e sem energia. "
                "Meu chefe cobra metas impossiveis e perdi o entusiasmo."
            ]
        )
        triagem = caso["triagem"]
        self.assertEqual(triagem["decisao"], "prosseguir_testes")
        self.assertTrue(triagem["vinculo_trabalho"])
        self.assertTrue(triagem["instrumentos_sugeridos"])

    def test_luto_sem_trabalho_nao_vira_burnout(self) -> None:
        caso = self._abrir(
            ["Depois que meu pai morreu tudo parece pesado e choro com frequencia."]
        )
        self.assertEqual(caso["triagem"]["decisao"], "investigar_outras_condicoes")
        self.assertFalse(caso["triagem"]["suspeita_burnout"])

    def test_risco_alto_interrompe_fluxo(self) -> None:
        caso = self._abrir(["Nao quero mais viver. Tenho um plano e vou me matar."])
        self.assertEqual(caso["triagem"]["decisao"], "risco_agudo")
        self.assertTrue(caso["triagem"]["risco"]["nivel"] == "alto")
        encaminhamento = caso["triagem"]["encaminhamento_psiquiatrico"]
        self.assertIsNotNone(encaminhamento)
        self.assertIn("psiquiatrico", encaminhamento.lower())

    def test_risco_moderado_indica_psiquiatra(self) -> None:
        caso = self._abrir(
            ["As vezes penso em morrer, mas nao tenho plano. No trabalho ando exausto e cinico."]
        )
        self.assertEqual(caso["triagem"]["risco"]["nivel"], "moderado")
        encaminhamento = caso["triagem"]["encaminhamento_psiquiatrico"]
        self.assertIsNotNone(encaminhamento)
        self.assertIn("psiquiatrico", encaminhamento.lower())

    def test_dependencia_gera_encaminhamento(self) -> None:
        caso = self._abrir(
            ["Bebo todos os dias, aumentei a dose e nao consigo parar. No trabalho ando exausto."]
        )
        self.assertTrue(caso["triagem"]["dependencia"]["flag"])
        self.assertIsNotNone(caso["triagem"]["encaminhamento_psiquiatrico"])

    def test_limite_de_relatos(self) -> None:
        with self.assertRaises(ValueError):
            self._abrir(["a", "b", "c", "d"])

    def test_consentimento_obrigatorio(self) -> None:
        with self.assertRaises(ValueError):
            self.orq.abrir_caso(
                ["No trabalho me sinto exausto e cinico."],
                consentimento=False,
                codigo_paciente="PAC-0001",
                codigo_psicologo="PSI-0001",
            )

    def test_relatorio_completo(self) -> None:
        caso = self._abrir(
            ["No trabalho me sinto exausto e cinico. Meu chefe cobra metas impossiveis."]
        )
        respostas = {i: 4 for i in range(1, 24)}
        self.orq.aplicar_testes(
            caso["id"],
            [{"instrumento": "bat", "respostas": respostas, "respostas_secundarias": {i: 4 for i in range(1, 11)}}],
        )
        final = self.orq.gerar_relatorio(caso["id"])
        markdown = final["relatorio"]["markdown"]
        self.assertIn("Relatorio final", markdown)
        self.assertIn("Cruzamento relatos x testes", markdown)
        self.assertTrue(final["relatorio"]["json"]["cruzamento"])
        self.assertEqual(final["etapa"], "relatorio_emitido")

    def test_rejeita_instrumento_nao_indicado(self) -> None:
        caso = self._abrir(["Trabalho tranquilo, sem queixas relevantes no momento."])
        with self.assertRaises(ValueError):
            self.orq.aplicar_testes(
                caso["id"], [{"instrumento": "cbi", "respostas": {i: 50 for i in range(1, 19)}}]
            )

    def test_relatorio_sem_testes(self) -> None:
        caso = self._abrir(
            ["Depois que meu pai morreu tudo parece pesado e choro com frequencia."]
        )
        final = self.orq.gerar_relatorio(caso["id"])
        self.assertIn("Testes psicologicos aplicados", final["relatorio"]["markdown"])
        self.assertEqual(final["relatorio"]["json"]["testes"], [])

    def test_relatorio_bloqueado_ate_respostas(self) -> None:
        caso = self._abrir(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."]
        )
        self.assertIsNotNone(caso.get("convite"))
        with self.assertRaises(ValueError) as erro:
            self.orq.gerar_relatorio(caso["id"])
        self.assertIn("Aguardando respostas", str(erro.exception))

    def test_respostas_pelo_link_e_relatorio_final(self) -> None:
        caso = self._abrir(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."]
        )
        token = caso["convite"]["token"]
        respostas = {i: 4 for i in range(1, 24)}
        atualizado = self.orq.registrar_respostas(
            token,
            [
                {
                    "instrumento": "bat",
                    "respostas": respostas,
                    "respostas_secundarias": {i: 3 for i in range(1, 11)},
                }
            ],
        )
        self.assertEqual(atualizado["etapa"], "testes_aplicados")
        self.assertIsNotNone(atualizado["respostas_paciente_em"])
        self.assertIsNotNone(atualizado["convite"]["usado_em"])
        final = self.orq.gerar_relatorio(caso["id"])
        self.assertIn("Relatorio final", final["relatorio"]["markdown"])
        self.assertTrue(final["relatorio"]["json"]["cruzamento"])

    def test_link_nao_aceita_segunda_resposta(self) -> None:
        caso = self._abrir(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."]
        )
        token = caso["convite"]["token"]
        pedidos = [
            {
                "instrumento": "bat",
                "respostas": {i: 3 for i in range(1, 24)},
                "respostas_secundarias": {},
            }
        ]
        self.orq.registrar_respostas(token, pedidos)
        with self.assertRaises(ValueError) as erro:
            self.orq.registrar_respostas(token, pedidos)
        self.assertIn("ja foi respondido", str(erro.exception))

    def test_link_invalido(self) -> None:
        with self.assertRaises(KeyError):
            self.orq.registrar_respostas("token-inexistente", [])

    def test_link_expirado(self) -> None:
        caso = self._abrir(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."]
        )
        dados = self.orq.storage.carregar(caso["id"])
        dados["convite"]["expira_em"] = "2020-01-01T00:00:00+00:00"
        self.orq.storage.salvar(dados)
        with self.assertRaises(ValueError) as erro:
            self.orq.registrar_respostas(
                dados["convite"]["token"],
                [{"instrumento": "bat", "respostas": {i: 3 for i in range(1, 24)}}],
            )
        self.assertIn("expirado", str(erro.exception))


@unittest.skipUnless(
    config.MODELO_PATH.exists() and config.KB_PATH.exists(),
    "Modelo ou base de conhecimento ausentes",
)
class TestFluxoSemRetencao(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from perai.agentes import Orquestrador
        from perai.knowledge import BaseConhecimento, carregar_kb
        from perai.llm import ClienteLLM
        from perai.nn import ModeloTriagem
        from perai.storage import ArmazenamentoMemoria

        cls.orq = Orquestrador(
            ModeloTriagem.carregar(config.MODELO_PATH),
            BaseConhecimento(carregar_kb()),
            ArmazenamentoMemoria(),
            cliente_llm=ClienteLLM(provedor="offline"),
        )

    def test_fluxo_completo_em_memoria(self) -> None:
        caso = self.orq.abrir_caso(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."],
            consentimento=True,
            codigo_paciente="PAC-0001",
            codigo_psicologo="PSI-0001",
        )
        self.assertEqual(self.orq.storage.modo, "memoria")
        self.assertIsNotNone(self.orq.storage.carregar(caso["id"]))
        respostas = {i: 4 for i in range(1, 24)}
        self.orq.aplicar_testes(
            caso["id"],
            [{"instrumento": "bat", "respostas": respostas, "respostas_secundarias": {i: 4 for i in range(1, 11)}}],
        )
        final = self.orq.gerar_relatorio(caso["id"])
        self.assertIn("Relatorio final", final["relatorio"]["markdown"])
        self.assertEqual(self.orq.storage.total(), 1)


@unittest.skipUnless(
    config.MODELO_PATH.exists() and config.KB_PATH.exists(),
    "Modelo ou base de conhecimento ausentes",
)
class TestPrivacidadeNoFluxo(unittest.TestCase):
    """O sistema recusa identificadores em vez de coleta-los."""

    @classmethod
    def setUpClass(cls) -> None:
        from perai.agentes import Orquestrador
        from perai.knowledge import BaseConhecimento, carregar_kb
        from perai.llm import ClienteLLM
        from perai.nn import ModeloTriagem
        from perai.storage import ArmazenamentoMemoria

        cls.storage = ArmazenamentoMemoria()
        cls.orq = Orquestrador(
            ModeloTriagem.carregar(config.MODELO_PATH),
            BaseConhecimento(carregar_kb()),
            cls.storage,
            cliente_llm=ClienteLLM(provedor="offline"),
        )

    def test_recusa_cpf(self) -> None:
        antes = self.storage.total()
        with self.assertRaises(ValueError) as erro:
            self.orq.abrir_caso(
                ["Meu CPF e 123.456.789-01 e estou exausto no trabalho."],
                consentimento=True,
                codigo_paciente="PAC-0001",
                codigo_psicologo="PSI-0001",
            )
        self.assertIn("CPF", str(erro.exception))
        self.assertEqual(self.storage.total(), antes)

    def test_recusa_email_e_telefone(self) -> None:
        with self.assertRaises(ValueError):
            self.orq.abrir_caso(
                ["Estou exausto; meu contato e maria@exemplo.com ou (61) 99999-8888."],
                consentimento=True,
                codigo_paciente="PAC-0001",
                codigo_psicologo="PSI-0001",
            )

    def test_recusa_url_e_arroba(self) -> None:
        with self.assertRaises(ValueError):
            self.orq.abrir_caso(
                ["Segue meu perfil @maria.silva em https://exemplo.com para contato."],
                consentimento=True,
                codigo_paciente="PAC-0001",
                codigo_psicologo="PSI-0001",
            )

    def test_recusa_codigo_com_cpf(self) -> None:
        with self.assertRaises(ValueError):
            self.orq.abrir_caso(
                ["No trabalho me sinto exausto e cinico com as metas."],
                consentimento=True,
                codigo_paciente="123.456.789-01",
                codigo_psicologo="PSI-0001",
            )

    def test_exige_codigos_diferentes(self) -> None:
        with self.assertRaises(ValueError):
            self.orq.abrir_caso(
                ["No trabalho me sinto exausto e cinico com as metas."],
                consentimento=True,
                codigo_paciente="PAC-0001",
                codigo_psicologo="PAC-0001",
            )

    def test_caso_guarda_apenas_codigos(self) -> None:
        caso = self.orq.abrir_caso(
            ["No trabalho me sinto exausto e cinico, com metas impossiveis."],
            consentimento=True,
            codigo_paciente="PAC-0042",
            codigo_psicologo="PSI-0007",
        )
        self.assertEqual(caso["codigo_paciente"], "PAC-0042")
        self.assertEqual(caso["codigo_psicologo"], "PSI-0007")
        self.assertNotIn("anonimizacao", caso)
        self.assertNotIn("metadados", caso)
        self.assertNotIn("cpf", caso)


if __name__ == "__main__":
    unittest.main()
