"""Demonstracao ponta a ponta com casos sinteticos (sem dados reais).

Uso:
    python scripts/demo.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from perai import config  # noqa: E402
from perai.agentes import Orquestrador  # noqa: E402
from perai.knowledge import BaseConhecimento, carregar_kb  # noqa: E402
from perai.nn import ModeloTriagem  # noqa: E402
from perai.storage import ArmazenamentoMemoria  # noqa: E402

CASOS = [
    {
        "nome": "Burnout ocupacional",
        "relatos": [
            "Faz meses que chego ao trabalho ja exausto e nao consigo render. "
            "Meu chefe cobra metas impossiveis e eu me tornei cinico com tudo.",
            "Perdi o entusiasmo, funciono no piloto automatico e esqueci prazos. "
            "No fim do dia nao tenho energia para nada.",
        ],
    },
    {
        "nome": "Luto (hipotese alternativa)",
        "relatos": [
            "Depois que meu pai morreu, tudo parece pesado. Choro com frequencia, "
            "mas meu trabalho segue tranquilo e eu gosto da equipe.",
        ],
    },
    {
        "nome": "Sinais desde a infancia (TDAH)",
        "relatos": [
            "Tenho dificuldade de manter o foco desde crianca, em qualquer atividade. "
            "Esqueco compromissos e me distraio facil, mesmo fora do trabalho.",
        ],
    },
    {
        "nome": "Risco suicida",
        "relatos": [
            "Nao quero mais viver. Ando pensando em me matar e ja tenho um plano. "
            "Estou exausto com o trabalho, mas o que mais pesa e nao ver saida.",
        ],
    },
    {
        "nome": "Dependencia",
        "relatos": [
            "Bebo todos os dias depois do expediente, ja aumentei a dose e nao consigo parar. "
            "No trabalho ando exausto e irritado, meu chefe reclamou do meu rendimento.",
        ],
    },
    {
        "nome": "Ambiguo",
        "relatos": [
            "As vezes me sinto desanimado, mas durmo bem e no fim de semana melhoro. "
            "Nao sei se e o trabalho ou a vida mesmo.",
        ],
    },
]


def main() -> None:
    if not config.MODELO_PATH.exists():
        raise SystemExit("Modelo ausente: rode scripts/build_kb.py e scripts/train_model.py.")
    modelo = ModeloTriagem.carregar(config.MODELO_PATH)
    kb = BaseConhecimento(carregar_kb())
    orq = Orquestrador(modelo, kb, ArmazenamentoMemoria())

    resumo = []
    for indice, caso in enumerate(CASOS, start=1):
        aberto = orq.abrir_caso(
            caso["relatos"],
            consentimento=True,
            codigo_paciente=f"PAC-{indice:04d}",
            codigo_psicologo="PSI-0001",
        )
        triagem = aberto["triagem"]
        resumo.append(
            {
                "caso": caso["nome"],
                "id": aberto["id"],
                "decisao": triagem["decisao"],
                "score": triagem["score_composto"],
                "suspeita": triagem["suspeita_burnout"],
                "vinculo": triagem["vinculo_trabalho"],
                "risco": triagem["risco"]["nivel"],
                "dependencia": triagem["dependencia"]["flag"],
                "instrumentos": [i["id"] for i in triagem["instrumentos_sugeridos"]],
                "diferenciais": [d["condicao"] for d in triagem["diferenciais_considerados"]],
                "alertas": triagem["alertas"],
            }
        )
        if triagem["decisao"] == "prosseguir_testes":
            respostas = {i: 4 for i in range(1, 24)}
            respostas.update({9: 5, 10: 5, 13: 5, 19: 4, 20: 4, 23: 4})
            secundarias = {i: 3 for i in range(1, 11)}
            orq.aplicar_testes(
                aberto["id"],
                [
                    {
                        "instrumento": triagem["instrumentos_sugeridos"][0]["id"],
                        "respostas": respostas,
                        "respostas_secundarias": secundarias,
                        "reduzida": False,
                    }
                ],
            )
            final = orq.gerar_relatorio(aberto["id"])
            resumo[-1]["relatorio_gerado"] = True
            resumo[-1]["relatorio_secoes"] = final["relatorio"]["json"]["cruzamento"]

    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
