"""Motor de triagem: relato -> compatibilidade com burnout, diferenciais e risco."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from . import instrumentos as instrumentos_mod
from .lexico import detectar_sinais
from .risco import avaliar_dependencia, avaliar_risco

LIMIAR_SIM = 0.45
PESOS_TRIAGEM = {"modelo": 0.40, "knn": 0.25, "regras": 0.35}


@dataclass
class Analise:
    relato_id: str
    texto: str
    modelo: dict
    explicacao: list[dict]
    sinais: dict
    semelhantes: list[dict]
    vinculo_trabalho: bool
    risco: dict
    dependencia: dict
    score: dict = field(default_factory=dict)
    alertas: list[str] = field(default_factory=list)


def _vinculo_trabalho(sinais: dict, texto: str) -> bool:
    if sinais.get("trabalho"):
        return True
    marcadores = ("no trabalho", "meu trabalho", "trabalho", "expediente", "chefe", "empresa")
    return any(m in texto.lower() for m in marcadores)


def _sinais_alternativos(sinais: dict) -> bool:
    return bool(sinais.get("exclusao")) and not sinais.get("trabalho")


def analisar_relato(relato_id: str, texto: str, modelo, kb) -> Analise:
    predicao = modelo.prever(texto)
    explicacao = modelo.explicar(texto, top_k=8)
    sinais = detectar_sinais(texto)
    risco = avaliar_risco(texto, kb)
    dependencia = avaliar_dependencia(texto, kb)
    semelhantes = kb.relatos_semelhantes(texto, k=5)
    vinculo = _vinculo_trabalho(sinais, texto)
    knn_sim = (
        sum(1 for s in semelhantes if s.get("rotulo") == "sim") / len(semelhantes)
        if semelhantes
        else 0.0
    )
    dims_primarias = sum(1 for d in ("exaustao", "distanciamento") if sinais.get(d))
    score_regras = min(
        1.0, 0.5 * dims_primarias + (0.25 if sinais.get("ineficacia") else 0.0) + (0.15 if vinculo else 0.0)
    )
    score_total = round(
        PESOS_TRIAGEM["modelo"] * predicao["probabilidades"]["sim"]
        + PESOS_TRIAGEM["knn"] * knn_sim
        + PESOS_TRIAGEM["regras"] * score_regras,
        4,
    )

    analise = Analise(
        relato_id=relato_id,
        texto=texto,
        modelo=predicao,
        explicacao=explicacao,
        sinais=sinais,
        semelhantes=semelhantes,
        vinculo_trabalho=vinculo,
        risco=risco,
        dependencia=dependencia,
        score={
            "total": score_total,
            "modelo": predicao["probabilidades"]["sim"],
            "knn": round(knn_sim, 3),
            "regras": round(score_regras, 3),
            "pesos": PESOS_TRIAGEM,
        },
    )
    if risco["nivel"] == "alto":
        analise.alertas.append("Risco suicida alto sinalizado neste relato.")
    if dependencia["flag"]:
        analise.alertas.append("Sinais de dependencia quimica/comportamental neste relato.")
    if _sinais_alternativos(sinais) and predicao["rotulo"] == "sim":
        analise.alertas.append(
            "Hipoteses alternativas (causa clinica/situacional) presentes; revisar atribuicao ao trabalho."
        )
    return analise


def _agregar_votos(analises: list[Analise]) -> dict:
    votos = {"sim": 0.0, "nao": 0.0, "ambiguo": 0.0}
    for a in analises:
        for rotulo, p in a.modelo["probabilidades"].items():
            votos[rotulo] += p
    total = sum(votos.values()) or 1.0
    return {k: v / total for k, v in votos.items()}


def consolidar(analises: list[Analise], kb) -> dict:
    votos = _agregar_votos(analises)
    score_medio = round(sum(a.score.get("total", 0.0) for a in analises) / len(analises), 3)
    vinculo = any(a.vinculo_trabalho for a in analises)
    risco_alto = any(a.risco["nivel"] == "alto" for a in analises)
    risco_moderado = any(a.risco["nivel"] == "moderado" for a in analises)
    depende = [a for a in analises if a.dependencia["flag"]]
    alternativas = [s for a in analises for s in a.sinais.get("exclusao", [])]
    suspeita = vinculo and score_medio >= LIMIAR_SIM

    diferenciais = _diferenciais(analises, kb, limite=4)

    if risco_alto:
        decisao = "risco_agudo"
        proximo = (
            "Interromper o fluxo de avaliacao de burnout e acionar o protocolo de risco "
            "suicida. Retomar a investigacao apenas apos estabilizacao e avaliacao clinica."
        )
    elif suspeita:
        decisao = "prosseguir_testes"
        proximo = (
            "Seguir para a etapa de testes psicologicos (BAT e/ou CBI-Br) e gerar relatorio "
            "parcial cruzando relatos e escores."
        )
    else:
        decisao = "investigar_outras_condicoes"
        proximo = (
            "Quadro nao compativel, no momento, com os criterios de burnout do CID-11 "
            "(exige contexto ocupacional e padrao de exaustao/distanciamento). Investigar as "
            "condicoes alternativas listadas antes de aplicar instrumentos de burnout."
        )

    instrumentos = (
        instrumentos_mod.selecionar({"sinais": _unir_sinais(analises)})
        if decisao == "prosseguir_testes"
        else []
    )

    encaminhamento_psiquiatrico = None
    if risco_alto:
        encaminhamento_psiquiatrico = (
            "Encaminhamento psiquiatrico imediato: risco suicida alto exige avaliacao "
            "presencial urgente em servico de emergencia/psiquiatria, articulada com a rede "
            "de saude mental."
        )
    elif risco_moderado:
        encaminhamento_psiquiatrico = (
            "Encaminhamento psiquiatrico prioritario: avaliacao presencial em 24-48h, com "
            "plano de seguranca e reforco da rede de apoio."
        )
    if depende:
        depende_encaminhamento = depende[0].dependencia["encaminhamento"]
        encaminhamento_psiquiatrico = (
            f"{encaminhamento_psiquiatrico} {depende_encaminhamento}".strip()
            if encaminhamento_psiquiatrico
            else depende_encaminhamento
        )

    return {
        "suspeita_burnout": bool(suspeita),
        "probabilidades_agregadas": {k: round(v, 4) for k, v in votos.items()},
        "vinculo_trabalho": vinculo,
        "score_composto": score_medio,
        "decisao": decisao,
        "proximo_passo": proximo,
        "confianca": round(max(votos.values()), 2),
        "instrumentos_sugeridos": instrumentos,
        "diferenciais_considerados": diferenciais,
        "alertas": _alertas(analises, risco_alto, risco_moderado, [d for d in depende]),
        "encaminhamento_psiquiatrico": encaminhamento_psiquiatrico,
        "risco": {
            "nivel": max(
                (a.risco["nivel"] for a in analises), key=lambda n: {"nenhum": 0, "baixo": 1, "moderado": 2, "alto": 3}[n]
            ),
            "por_relato": [{"relato": a.relato_id, **a.risco} for a in analises],
        },
        "dependencia": {
            "flag": bool(depende),
            "por_relato": [
                {"relato": a.relato_id, **a.dependencia} for a in analises if a.dependencia["mencoes"]
            ],
        },
        "por_relato": [
            {
                "relato": a.relato_id,
                "rotulo": a.modelo["rotulo"],
                "probabilidades": a.modelo["probabilidades"],
                "score": a.score,
                "vinculo_trabalho": a.vinculo_trabalho,
                "sinais": {k: v for k, v in a.sinais.items() if v},
                "explicacao": a.explicacao,
                "semelhantes": [
                    {"id": s["id"], "rotulo": s.get("rotulo"), "score": s["score"], "texto": s["texto"][:160]}
                    for s in a.semelhantes[:3]
                ],
            }
            for a in analises
        ],
        "fontes": [
            {"id": "cid11", "fonte": "OMS - CID-11 (QD85, 2022/2024)"},
            {"id": "dataset_cid11", "fonte": "dataset_cid11_burnout.csv"},
            {"id": "dataset_confusao", "fonte": "dataset_confusao_diagnostica.csv"},
            {"id": "dataset_risco", "fonte": "dataset_risco_suicidio.csv"},
        ],
    }


def _unir_sinais(analises: list[Analise]) -> dict:
    uniao: dict[str, list[str]] = {}
    for a in analises:
        for dimensao, termos in a.sinais.items():
            if termos:
                uniao.setdefault(dimensao, [])
                uniao[dimensao].extend(t for t in termos if t not in uniao[dimensao])
    return uniao


def _diferenciais(analises: list[Analise], kb, limite: int = 4) -> list[dict]:
    contagem: dict[str, dict] = {}
    for a in analises:
        for vizinho in kb.diferenciais_semelhantes(a.texto, k=5):
            condicao = vizinho.get("condicao") or "outra causa"
            if condicao in ("burnout",):
                continue
            registro = contagem.setdefault(
                condicao,
                {"condicao": condicao, "score": 0.0, "n": 0, "exemplos": []},
            )
            registro["score"] += vizinho["score"]
            registro["n"] += 1
            if len(registro["exemplos"]) < 2:
                registro["exemplos"].append(
                    {"id": vizinho["id"], "relato": vizinho["texto"][:180], "justificativa": vizinho.get("justificativa", "")}
                )
    ordenados = sorted(contagem.values(), key=lambda r: (r["n"], r["score"]), reverse=True)
    return ordenados[:limite]


def _alertas(analises: list[Analise], risco_alto: bool, risco_moderado: bool, dependentes: list) -> list[str]:
    alertas: list[str] = []
    if risco_alto:
        alertas.append("Risco suicida alto: protocolo de seguranca tem prioridade sobre a triagem.")
    elif risco_moderado:
        alertas.append("Risco suicida moderado: priorizar avaliacao clinica e plano de seguranca.")
    if dependentes:
        alertas.append("Dependencia quimica/comportamental: sugerir encaminhamento psiquiatrico.")
    if len(analises) >= 2:
        rotulos = {a.modelo["rotulo"] for a in analises}
        if len(rotulos) > 1:
            alertas.append("Relatos divergentes entre si: revisar cronologia e fontes de informacao.")
    if all(not a.vinculo_trabalho for a in analises):
        alertas.append("Nenhum relato descreve contexto ocupacional; criterio do CID-11 nao atendido.")
    return alertas
