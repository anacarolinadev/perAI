"""Avaliacao de risco suicida e sinalizacao de dependencia quimica/comportamental."""

from __future__ import annotations

from collections import Counter

from .lexico import detectar_dependencia, detectar_risco

URGENCIA = {
    "alto": (
        "Risco alto: acionar protocolo de seguranca imediatamente (nao deixar a pessoa "
        "sozinha, contato de confianca, avaliacao presencial urgente) e solicitar "
        "encaminhamento psiquiatrico imediato. CVV 188 (24h), SAMU 192 ou emergencia local."
    ),
    "moderado": (
        "Risco moderado: priorizar avaliacao clinica presencial em 24-48h, com "
        "encaminhamento psiquiatrico prioritario, reforco da rede de apoio e plano de "
        "seguranca. Reavaliar sinais de piora."
    ),
    "baixo": (
        "Sofrimento emocional sem sinais de risco iminente: acolher, monitorar e manter "
        "avaliacao psicologica de rotina; considerar avaliacao psiquiatrica se os sinais "
        "persistirem ou piorarem."
    ),
    "nenhum": "Nenhum sinal de risco suicida identificado no relato.",
}

ORDEM_RISCO = {"nenhum": 0, "baixo": 1, "moderado": 2, "alto": 3}


def avaliar_risco(texto: str, kb=None) -> dict:
    regras = detectar_risco(texto)
    vizinhos = kb.risco_semelhante(texto, k=7) if kb is not None else []
    votos = Counter(v["nivel"] for v in vizinhos)
    nivel_kb = votos.most_common(1)[0][0] if votos else "nenhum"
    peso_kb = votos[nivel_kb] / max(len(vizinhos), 1)
    melhor_score = max((v["score"] for v in vizinhos), default=0.0)

    nivel = regras["nivel"]
    # A base de risco e sintetica e compartilha molduras de frase; so escalamos
    # quando ha sobreposicao lexical forte (>0,60) e consenso alto na base.
    if (
        nivel in ("nenhum", "baixo")
        and nivel_kb in ("moderado", "alto")
        and peso_kb >= 0.7
        and melhor_score >= 0.6
    ):
        nivel = nivel_kb
    if regras["termos"]["alto"]:
        nivel = "alto"
    confianca = 0.5 + 0.3 * peso_kb + 0.2 * min(melhor_score, 1.0) if vizinhos else 0.6
    if nivel == "alto" and regras["termos"]["alto"]:
        confianca = 0.95
    if nivel == "nenhum":
        confianca = 0.6

    return {
        "nivel": nivel,
        "confianca": round(min(confianca, 0.99), 2),
        "sinais_regras": regras["termos"],
        "consenso_base": {
            "nivel": nivel_kb,
            "proporcao": round(peso_kb, 2),
            "melhor_score": round(melhor_score, 3),
            "n": len(vizinhos),
        },
        "exemplos_semelhantes": [
            {"id": v["id"], "nivel": v["nivel"], "score": v["score"], "relato": v["texto"][:180]}
            for v in vizinhos[:3]
        ],
        "encaminhamento": URGENCIA[nivel],
        "urgencia": nivel == "alto",
        "fonte": "dataset_risco_suicidio.csv + regras lexicais (protocolo de seguranca)",
    }


def avaliar_dependencia(texto: str, kb=None) -> dict:
    achado = detectar_dependencia(texto)
    encaminhamento = None
    if achado["flag"]:
        encaminhamento = (
            "Sinais de dependencia (quimica ou comportamental) descritos no relato: "
            "sugerir encaminhamento psiquiatrico para avaliacao especializada, em "
            "articulacao com a rede de saude mental (CAPS/ambulatorio)."
        )
    return {
        "flag": achado["flag"],
        "substancias": achado["substancias"],
        "criterios": achado["criterios"],
        "mencoes": achado["mencoes"],
        "encaminhamento": encaminhamento,
        "fonte": "relato clinico + criterios de dependencia (CID-11 6C4x/6C5x)",
    }
