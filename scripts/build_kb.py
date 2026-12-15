"""Constroi a base de conhecimento (data/knowledge/kb.json) a partir do acervo.

Uso:
    python scripts/build_kb.py [--origem CAMINHO]

O script copia os datasets para data/bruto (reprodutibilidade), extrai os itens
dos instrumentos e registra trechos-fonte com citacao, alem dos manifestos com
hash SHA-256.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ORIGEM_PADRAO = RAIZ

DATASETS = [
    "dataset_cid11_burnout.csv",
    "dataset_confusao_diagnostica.csv",
    "dataset_risco_suicidio.csv",
]


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def _ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def trechos_fonte() -> list[dict]:
    return [
        {
            "id": "cid11_qd85",
            "tipo": "definicao",
            "fonte": "OMS - CID-11, capitulo 24 (QD85 Burn-out), 2022/2024",
            "texto": (
                "Esgotamento (burn-out) e uma sindrome conceituada como resultante de estresse "
                "cronico no local de trabalho que nao foi gerenciado com sucesso. E caracterizada "
                "por tres dimensoes: 1) sensacao de esgotamento de energia ou exaustao; 2) aumento "
                "da distancia mental do trabalho, ou sentimentos de negativismo ou cinismo "
                "relacionados ao trabalho; e 3) sensacao de ineficacia e falta de realizacao. O "
                "esgotamento refere-se especificamente a fenomenos no contexto ocupacional e nao "
                "deve ser aplicado para descrever experiencias em outras areas da vida."
            ),
        },
        {
            "id": "cid11_nao_doenca",
            "tipo": "criterio",
            "fonte": "OMS - CID-11 / nota de classificacao (2022/2024)",
            "texto": (
                "O esgotamento e classificado na CID-11 como fenomeno ocupacional (QD85) e nao "
                "como condicao medica; por isso nao deve ser usado como diagnostico de doenca. "
                "A avaliacao clinica deve excluir quadros que expliquem melhor os sintomas, como "
                "transtornos de ansiedade ou depressao, transtornos associados ao estresse, "
                "transtorno de ajustamento e causas medicas."
            ),
        },
        {
            "id": "bat_dimensoes",
            "tipo": "instrumento",
            "fonte": "BAT - versao brasileira para o trabalho (BAT-Brazil-3.pdf)",
            "texto": (
                "O BAT avalia quatro dimensoes primarias: exaustao, distanciamento mental, "
                "declinio no controle cognitivo e declinio no controle emocional, alem de "
                "queixas psicologicas e psicossomaticas como sintomas secundarios. A versao "
                "brasileira para o trabalho tem 23 itens primarios; a versao reduzida tem 12 "
                "itens marcados com asterisco no formulario."
            ),
        },
        {
            "id": "bat_sem_corte",
            "tipo": "limitacao",
            "fonte": "Schaufeli, Desart & De Witte (2020), IJERPH 17(24):9495",
            "texto": (
                "Ainda nao estao disponiveis pontos de corte clinicamente validados para o BAT. "
                "Um diagnostico abrangente de burnout nao pode ser feito exclusivamente com base "
                "no BAT ou em qualquer outro questionario; ele requer entrevista clinica completa "
                "realizada por profissional treinado."
            ),
        },
        {
            "id": "cbi_estrutura",
            "tipo": "instrumento",
            "fonte": "CBI-Br - manual do acervo (CBI_gabarito.pdf)",
            "texto": (
                "O CBI-Br avalia burnout em tres subescalas: burnout pessoal (PB, itens 1-6), "
                "burnout relacionado ao trabalho (WB, itens 7-12) e burnout relacionado a "
                "colegas/clientes (CB). A pontuacao vai de 0 a 100 por item (Nunca=0, "
                "Sempre=100) e o escore da subescala e a media aritmetica."
            ),
        },
        {
            "id": "cbi_sem_corte",
            "tipo": "limitacao",
            "fonte": "Rocha et al. (2020), Psicologia: Reflexao e Critica 33:11",
            "texto": (
                "O estudo brasileiro de validacao do CBI em trabalhadores universitarios nao "
                "apresenta pontos de corte clinicos. Faixas interpretativas baseadas em estudos "
                "internacionais sao apenas referenciais e nao devem ser usadas isoladamente para "
                "diagnostico."
            ),
        },
        {
            "id": "ecb_fatores",
            "tipo": "instrumento",
            "fonte": "Tamayo & Troccoli (2009), Estudos de Psicologia 14(3):213-221",
            "texto": (
                "A Escala de Caracterizacao do Burnout (ECB) possui 35 itens e tres fatores: "
                "exaustao emocional (alfa=0,93), desumanizacao (alfa=0,84) e decepcao no trabalho "
                "(alfa=0,90). Os itens nao estao disponiveis no PDF do acervo, portanto a "
                "apuracao nao e feita no MVP."
            ),
        },
        {
            "id": "cfp_ia_auxiliar",
            "tipo": "etica",
            "fonte": "CFP - Inteligencia Artificial na Psicologia: guia para uma pratica etica e responsavel (2025), p.16",
            "texto": (
                "A IA deve servir como ferramenta de apoio, jamais como substituto da atuacao "
                "humana. E dever da psicologa informar claramente aos pacientes sobre o uso de "
                "tecnologias baseadas em IA, explicando objetivos, riscos e criterios de "
                "funcionamento, e garantir transparencia nas decisoes automatizadas."
            ),
        },
        {
            "id": "cfp_lgpd",
            "tipo": "etica",
            "fonte": "CFP - InteligenciaArtificial na Psicologia (2025), secao LGPD",
            "texto": (
                "O tratamento de dados sensiveis sem base legal adequada viola a LGPD. O "
                "consentimento deve ser previo, especifico e registrado, garantindo que a pessoa "
                "compreenda a finalidade e as limitacoes do uso da tecnologia."
            ),
        },
        {
            "id": "cfp_resolucao_9_2024",
            "tipo": "etica",
            "fonte": "Resolucao CFP no 9, de 18/07/2024 (exercicio mediado por TDICs)",
            "texto": (
                "Os testes psicologicos utilizados em servico mediado por TDICs devem ter parecer "
                "favoravel do SATEPSI, com padronizacao e normatizacao especifica para tal "
                "finalidade. A profissional deve avaliar a viabilidade das ferramentas digitais e "
                "garantir meios de atender demandas de urgencia e emergencia."
            ),
        },
        {
            "id": "cfp_nota_2026",
            "tipo": "etica",
            "fonte": "CFP - Nota publica sobre testes psicologicos em modalidades de aplicacao (2026)",
            "texto": (
                "A psicologa deve utilizar o teste exclusivamente na modalidade de aplicacao para "
                "a qual o instrumento possui parecer favoravel no SATEPSI. A simples "
                "disponibilizacao de um teste em plataforma digital nao autoriza sua aplicacao "
                "online (remota)."
            ),
        },
        {
            "id": "diferenciais_tdah",
            "tipo": "diferencial",
            "fonte": "dataset_confusao_diagnostica.csv (padrao consolidado)",
            "texto": (
                "Sintomas de desatencao presentes desde a infancia e em multiplos contextos, sem "
                "relacao com sobrecarga ocupacional recente, sugerem investigacao de TDAH e nao "
                "de burnout."
            ),
        },
        {
            "id": "diferenciais_depressao",
            "tipo": "diferencial",
            "fonte": "dataset_confusao_diagnostica.csv (padrao consolidado)",
            "texto": (
                "Humor deprimido persistente, anedonia e sintomas fora do contexto de trabalho "
                "apontam para investigacao de episodio depressivo; a exaustao isolada nao "
                "distingue burnout de depressao."
            ),
        },
        {
            "id": "diferenciais_ajustamento",
            "tipo": "diferencial",
            "fonte": "dataset_confusao_diagnostica.csv (padrao consolidado)",
            "texto": (
                "Sintomas iniciados apos evento de vida identificavel (luto, nascimento de filho, "
                "doenca, mudanca) sugerem transtorno de ajustamento ou causa clinica situacional, "
                "exigindo avaliacao medica/psicologica antes de atribuir ao trabalho."
            ),
        },
    ]


def construir(origem: Path) -> dict:
    bruto = RAIZ / "data" / "bruto"
    bruto.mkdir(parents=True, exist_ok=True)
    manifestos = []
    for nome in DATASETS:
        src = origem / nome
        dst = bruto / nome
        if src.exists():
            shutil.copy2(src, dst)
        elif not dst.exists():
            raise FileNotFoundError(
                f"Dataset nao encontrado: {src} (e nao existe copia em {dst}). "
                "Rode com --origem apontando para a pasta do projeto original."
            )
        manifestos.append({"arquivo": nome, "sha256": _sha256(dst), "bytes": dst.stat().st_size})

    cid11 = _ler_csv(bruto / "dataset_cid11_burnout.csv")
    confusao = _ler_csv(bruto / "dataset_confusao_diagnostica.csv")
    risco = _ler_csv(bruto / "dataset_risco_suicidio.csv")

    exemplos_cid11 = [
        {
            "id": int(linha["id"]),
            "texto": linha["texto"].strip(),
            "rotulo": linha["rotulo (sim/nao/ambiguo)"].strip(),
            "ligacao_trabalho": linha["ligacao_com_trabalho (sim/nao)"].strip(),
        }
        for linha in cid11
        if linha["texto"].strip()
    ]
    diferenciais = [
        {
            "id": int(linha["id"]),
            "relato": linha["relato"].strip(),
            "possibilidade_burnout": linha["possibilidade_burnout"].strip(),
            "condicao": linha["condicao_provavel"].strip(),
            "justificativa": linha["justificativa"].strip(),
        }
        for linha in confusao
        if linha["relato"].strip()
    ]
    risco_exemplos = [
        {
            "id": int(linha["id"]),
            "relato": linha["relato"].strip(),
            "nivel": linha["nivel_risco"].strip(),
            "tipo_sinal": linha["tipo_sinal"].strip(),
            "palavras_chave": linha["palavras_chave"].strip(),
            "urgente": linha["encaminhamento_urgente"].strip(),
        }
        for linha in risco
        if linha["relato"].strip()
    ]

    sys.path.insert(0, str(RAIZ / "src"))
    from perai import instrumentos  # noqa: E402

    kb = {
        "meta": {
            "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "origem": str(origem),
            "datasets": manifestos,
            "n_exemplos_cid11": len(exemplos_cid11),
            "n_diferenciais": len(diferenciais),
            "n_risco": len(risco_exemplos),
            "versao": "1.0",
        },
        "cid11": {
            "codigo": "QD85",
            "definicao": trechos_fonte()[0]["texto"],
            "dimensoes": [
                "esgotamento de energia ou exaustao",
                "aumento da distancia mental do trabalho / negativismo ou cinismo",
                "sensacao de ineficacia e falta de realizacao",
            ],
            "requisito_contexto": "fenomenos no contexto ocupacional",
            "exclusoes": [
                "transtornos de ansiedade ou depressao",
                "transtornos associados ao estresse",
                "transtorno de ajustamento",
                "causas medicas (ex.: hipotireoidismo, apneia do sono, anemia)",
                "uso de substancias",
            ],
            "observacao": "Nao e classificada como condicao medica; nao gera diagnostico isolado.",
            "fonte": "OMS - CID-11 (QD85), 2022/2024",
        },
        "instrumentos": {i.id: i.para_dict() for i in instrumentos.INSTRUMENTOS.values()},
        "dependencia": {
            "tipos": ["alcool", "drogas", "jogos/apostas", "medicamentos"],
            "encaminhamento": (
                "Sugerir encaminhamento psiquiatrico para avaliacao de dependencia, "
                "preferencialmente articulado com CAPS/ambulatorio de saude mental."
            ),
            "fonte": "CID-11 (6C4x/6C5x) + relatos do acervo",
        },
        "trechos": trechos_fonte(),
        "exemplos_cid11": exemplos_cid11,
        "diferenciais": diferenciais,
        "risco_exemplos": risco_exemplos,
    }
    return kb


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origem", type=Path, default=ORIGEM_PADRAO)
    args = parser.parse_args()

    kb = construir(args.origem)
    destino = RAIZ / "data" / "knowledge" / "kb.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(kb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        f"KB gerada: {destino} ({destino.stat().st_size / 1024:.0f} KB) | "
        f"{kb['meta']['n_exemplos_cid11']} relatos, {kb['meta']['n_diferenciais']} diferenciais, "
        f"{kb['meta']['n_risco']} casos de risco, {len(kb['trechos'])} trechos."
    )


if __name__ == "__main__":
    main()
