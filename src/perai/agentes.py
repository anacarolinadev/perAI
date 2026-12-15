"""Agentes que cooperam no fluxo de triagem, avaliacao e relatorio."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import config, instrumentos, monitor, relatorio
from .llm import ClienteLLM, RespostaLLM
from .privacidade import validar_codigo, validar_relato
from .storage import Armazenamento, hash_texto, novo_id
from .triagem import consolidar, analisar_relato


@dataclass
class Agente:
    nome: str
    papel: str
    ferramentas: list[str]
    trace: list[dict] = field(default_factory=list)

    def registrar(self, acao: str, detalhes: dict, duracao_ms: float | None = None) -> None:
        self.trace.append(
            {
                "agente": self.nome,
                "acao": acao,
                "detalhes": detalhes,
                "duracao_ms": round(duracao_ms, 1) if duracao_ms is not None else None,
            }
        )


class AgenteTriagem(Agente):
    def __init__(self) -> None:
        super().__init__(
            nome="AgenteTriagem",
            papel="Classificar relatos, checar criterios do CID-11, risco e dependencia",
            ferramentas=["classificador_burnout", "base_conhecimento", "avaliador_risco", "avaliador_dependencia"],
        )

    def executar(self, relatos: list[dict], modelo, kb) -> tuple[list, dict]:
        self.trace = []
        inicio = time.perf_counter()
        analises = [analisar_relato(r["id"], r["texto"], modelo, kb) for r in relatos]
        self.registrar(
            "analise_relatos",
            {
                "n_relatos": len(analises),
                "rotulos": [a.modelo["rotulo"] for a in analises],
                "risco": [a.risco["nivel"] for a in analises],
                "dependencia": [a.dependencia["flag"] for a in analises],
            },
        )
        triagem = consolidar(analises, kb)
        triagem["trace"] = self.trace
        self.registrar(
            "consolidacao",
            {
                "decisao": triagem["decisao"],
                "suspeita": triagem["suspeita_burnout"],
                "instrumentos": [i["id"] for i in triagem["instrumentos_sugeridos"]],
            },
            (time.perf_counter() - inicio) * 1000,
        )
        monitor.inc("casos_triados")
        return analises, triagem


class AgenteAvaliacao(Agente):
    def __init__(self) -> None:
        super().__init__(
            nome="AgenteAvaliacao",
            papel="Aplicar e apurar instrumentos psicologicos indicados",
            ferramentas=["banco_itens", "apuracao_escores", "alertas_clinicos"],
        )

    def executar(self, caso: dict) -> list[dict]:
        self.trace = []
        inicio = time.perf_counter()
        aplicados = []
        for pedido in caso.get("pedidos_testes", []):
            instrumento_id = pedido["instrumento"]
            resultado = instrumentos.aplicar(
                instrumento_id,
                pedido.get("respostas", {}),
                pedido.get("respostas_secundarias"),
                bool(pedido.get("reduzida")),
            )
            aplicados.append({"instrumento": instrumento_id, "resultado": resultado})
            self.registrar(
                "apuracao",
                {
                    "instrumento": instrumento_id,
                    "faixas": {k: v.get("faixa") for k, v in resultado.get("escalas", {}).items()},
                },
            )
        monitor.inc("testes_aplicados", len(aplicados))
        self.registrar("fim_avaliacao", {"n_testes": len(aplicados)}, (time.perf_counter() - inicio) * 1000)
        return aplicados


class AgenteRelatorio(Agente):
    def __init__(self, cliente_llm: ClienteLLM | None = None) -> None:
        super().__init__(
            nome="AgenteRelatorio",
            papel="Cruzar relatos e testes e redigir o relatorio parcial",
            ferramentas=["cruzamento_relato_teste", "llm_api", "modelo_de_texto"],
        )
        self.cliente = cliente_llm or ClienteLLM()

    def executar(self, caso: dict) -> dict:
        self.trace = []
        inicio = time.perf_counter()
        resposta = self._narrativa(caso)
        self.registrar(
            "narrativa",
            {"origem": resposta.origem, "provedor": resposta.provedor, "erro": resposta.erro},
            resposta.latencia_ms,
        )
        saida = relatorio.montar_relatorio(caso, resposta)
        self.registrar(
            "relatorio",
            {"cruzamentos": len(saida["json"]["cruzamento"]), "secoes": 10},
            (time.perf_counter() - inicio) * 1000,
        )
        monitor.inc("relatorios_gerados")
        return saida

    def _narrativa(self, caso: dict) -> RespostaLLM:
        triagem = caso.get("triagem") or {}
        n_relatos = len(caso.get("relatos", []))
        sintese = (
            "Dados fixos da triagem (nao altere):\n"
            f"- suspeita_burnout = {'SIM' if triagem.get('suspeita_burnout') else 'NAO'}\n"
            f"- vinculo_ocupacional = {'SIM' if triagem.get('vinculo_trabalho') else 'NAO'}\n"
            f"- decisao = {triagem.get('decisao')}\n"
            f"- risco = {(triagem.get('risco') or {}).get('nivel')}\n"
            f"- instrumentos = {[i['id'] for i in triagem.get('instrumentos_sugeridos', [])]}\n"
            f"- relatos = {n_relatos} (do mesmo paciente)"
        )
        sistema = (
            "Voce e um assistente academico de apoio a psicologos. Escreva um unico paragrafo "
            "objetivo (5 a 8 linhas) sintetizando a triagem de UM paciente. Siga as regras: "
            "1) use somente os valores fornecidos; 2) se suspeita_burnout = NAO, escreva "
            "'Nao ha suspeita de burnout neste caso'; 3) se vinculo_ocupacional = NAO, escreva "
            "'Nao foi identificado vinculo ocupacional'; 4) se risco = nenhum, escreva 'Nao "
            "foram identificados sinais de risco'; 5) nunca afirme o contrario dos valores; "
            "6) nao invente numeros, causas, condutas ou diagnosticos. Responda em portugues "
            "do Brasil, em texto corrido, sem titulos."
        )
        return self.cliente.gerar(sistema, sintese)


class Orquestrador:
    """Coordena os tres agentes e mantem o estado do caso."""

    def __init__(
        self,
        modelo,
        kb,
        armazenamento: Armazenamento | None = None,
        cliente_llm: ClienteLLM | None = None,
    ) -> None:
        self.modelo = modelo
        self.kb = kb
        self.storage = armazenamento or Armazenamento()
        self.triagem_agent = AgenteTriagem()
        self.avaliacao_agent = AgenteAvaliacao()
        self.relatorio_agent = AgenteRelatorio(cliente_llm)

    def abrir_caso(
        self,
        relatos: list[str],
        consentimento: bool,
        codigo_paciente: str,
        codigo_psicologo: str,
    ) -> dict:
        if not consentimento:
            raise ValueError("Consentimento informado e obrigatorio para processar dados sensiveis (LGPD art. 11).")
        if not 1 <= len(relatos) <= 3:
            raise ValueError("O sistema aceita entre 1 e 3 relatos do mesmo paciente.")
        codigo_paciente = validar_codigo("codigo_paciente", codigo_paciente)
        codigo_psicologo = validar_codigo("codigo_psicologo", codigo_psicologo)
        if codigo_paciente == codigo_psicologo:
            raise ValueError("Os codigos de paciente e de psicologo devem ser diferentes.")
        caso_id = novo_id()
        relatos_validados = []
        for i, texto in enumerate(relatos, start=1):
            validado = validar_relato(texto, i)
            relatos_validados.append(
                {"id": f"relato-{i}", "texto": validado, "hash": hash_texto(validado)}
            )
        caso = {
            "id": caso_id,
            "criado_em": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "etapa": "triagem",
            "consentimento": True,
            "codigo_paciente": codigo_paciente,
            "codigo_psicologo": codigo_psicologo,
            "relatos": relatos_validados,
            "modelo_versao": getattr(self.modelo, "versao", "desconhecida"),
            "trace": [],
        }
        _, triagem = self.triagem_agent.executar(relatos_validados, self.modelo, self.kb)
        caso["triagem"] = triagem
        caso["trace"].extend(self.triagem_agent.trace)
        caso["etapa"] = (
            "aguardando_testes"
            if triagem["decisao"] == "prosseguir_testes"
            else "concluido_sem_testes"
        )
        if triagem["decisao"] == "prosseguir_testes":
            caso["convite"] = self._novo_convite()
        self.storage.salvar(caso)
        monitor.inc("casos_abertos")
        return caso

    def aplicar_testes(self, caso_id: str, pedidos: list[dict]) -> dict:
        caso = self.storage.carregar(caso_id)
        if caso is None:
            raise KeyError(f"Caso {caso_id} nao encontrado.")
        if caso.get("triagem", {}).get("decisao") != "prosseguir_testes":
            raise ValueError(
                "Testes de burnout nao indicados para este caso (decisao: "
                f"{caso.get('triagem', {}).get('decisao')})."
            )
        permitidos = {i["id"] for i in caso["triagem"]["instrumentos_sugeridos"]}
        for pedido in pedidos:
            if pedido["instrumento"] not in permitidos:
                raise ValueError(
                    f"Instrumento {pedido['instrumento']} nao indicado para este caso. "
                    f"Indicados: {sorted(permitidos)}"
                )
        caso["pedidos_testes"] = pedidos
        caso["testes"] = self.avaliacao_agent.executar(caso)
        caso["trace"].extend(self.avaliacao_agent.trace)
        if caso.get("convite"):
            caso["convite"]["usado_em"] = _agora_iso()
        caso["etapa"] = "testes_aplicados"
        self.storage.salvar(caso)
        return caso

    def criar_convite(self, caso_id: str) -> dict:
        """Cria (ou reaproveita) o link publico para o paciente responder aos testes."""
        caso = self.storage.carregar(caso_id)
        if caso is None:
            raise KeyError(f"Caso {caso_id} nao encontrado.")
        if caso.get("triagem", {}).get("decisao") != "prosseguir_testes":
            raise ValueError("Este caso nao indicou testes; nao ha link para o paciente.")
        if caso.get("convite") and not caso["convite"].get("usado_em") and not _expirado(caso["convite"]):
            return caso
        caso["convite"] = self._novo_convite()
        caso["etapa"] = "aguardando_testes"
        self.storage.salvar(caso)
        return caso

    def caso_por_token(self, token: str) -> dict | None:
        return self.storage.buscar_por_token(token)

    def registrar_respostas(self, token: str, pedidos: list[dict]) -> dict:
        """Registra as respostas enviadas pelo paciente pelo link publico."""
        caso = self.storage.buscar_por_token(token)
        if caso is None:
            raise KeyError("Link de testes invalido.")
        convite = caso.get("convite") or {}
        if convite.get("usado_em"):
            raise ValueError("Este link ja foi respondido.")
        if _expirado(convite):
            raise ValueError("Link de testes expirado. Solicite um novo link ao psicologo.")
        if caso.get("triagem", {}).get("decisao") != "prosseguir_testes":
            raise ValueError("Este caso nao indicou testes de burnout.")
        permitidos = {i["id"] for i in caso["triagem"]["instrumentos_sugeridos"]}
        for pedido in pedidos:
            if pedido["instrumento"] not in permitidos:
                raise ValueError(
                    f"Instrumento {pedido['instrumento']} nao indicado para este caso. "
                    f"Indicados: {sorted(permitidos)}"
                )
        caso["pedidos_testes"] = pedidos
        caso["testes"] = self.avaliacao_agent.executar(caso)
        caso["trace"].extend(self.avaliacao_agent.trace)
        caso["respostas_paciente_em"] = _agora_iso()
        convite["usado_em"] = _agora_iso()
        caso["convite"] = convite
        caso["etapa"] = "testes_aplicados"
        self.storage.salvar(caso)
        monitor.inc("respostas_paciente")
        return caso

    def gerar_relatorio(self, caso_id: str) -> dict:
        caso = self.storage.carregar(caso_id)
        if caso is None:
            raise KeyError(f"Caso {caso_id} nao encontrado.")
        if (
            caso.get("triagem", {}).get("decisao") == "prosseguir_testes"
            and not caso.get("testes")
        ):
            raise ValueError(
                "Aguardando respostas do paciente. Compartilhe o link de testes e emita o "
                "relatorio final somente apos o registro das respostas."
            )
        if caso.get("etapa") not in (
            "aguardando_testes",
            "testes_aplicados",
            "concluido_sem_testes",
            "relatorio_emitido",
        ):
            raise ValueError(
                "Relatorio parcial exige triagem concluida e, quando indicado, testes aplicados."
            )
        saida = self.relatorio_agent.executar(caso)
        caso["relatorio"] = saida
        caso["trace"].extend(self.relatorio_agent.trace)
        caso["etapa"] = "relatorio_emitido"
        self.storage.salvar(caso)
        return caso

    def _novo_convite(self) -> dict:
        agora = datetime.now(timezone.utc)
        return {
            "token": secrets.token_urlsafe(24),
            "criado_em": agora.isoformat(timespec="seconds"),
            "expira_em": (agora + timedelta(days=config.CONVITE_TTL_DIAS)).isoformat(timespec="seconds"),
            "usado_em": None,
        }

    def detalhar(self, caso_id: str) -> dict | None:
        return self.storage.carregar(caso_id)


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _expirado(convite: dict) -> bool:
    expira = convite.get("expira_em")
    if not expira:
        return True
    try:
        return datetime.fromisoformat(expira) <= datetime.now(timezone.utc)
    except ValueError:
        return True
