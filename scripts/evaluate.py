"""Avaliacao experimental: metricas, vazamento de template, vies e generalizacao.

Uso:
    python scripts/evaluate.py [--sem-externo]

Gera data/artifacts/avaliacao.json e docs/avaliacao_modelo.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from perai import config, nn  # noqa: E402
from perai.lexico import detectar_sinais  # noqa: E402
from perai.texto import VetorizadorHashing, normalizar  # noqa: E402

from train_model import carregar_confusao, carregar_dataset, dividir  # noqa: E402


def _ngramas_palavras(texto: str, n: int = 8) -> set[str]:
    palavras = normalizar(texto).split()
    return {" ".join(palavras[i : i + n]) for i in range(max(0, len(palavras) - n + 1))}


def analise_vazamento(textos: list[str], treino: np.ndarray, teste: np.ndarray) -> dict:
    ngramas_treino: set[str] = set()
    for i in treino:
        ngramas_treino |= _ngramas_palavras(textos[i])
    com_sobreposicao = sum(1 for i in teste if _ngramas_palavras(textos[i]) & ngramas_treino)
    return {
        "n_teste": int(len(teste)),
        "com_ngrama_comum_8": int(com_sobreposicao),
        "proporcao": round(com_sobreposicao / max(len(teste), 1), 3),
        "observacao": "Sobreposicao alta indica templates repetidos entre treino e teste.",
    }


def analise_vies(textos: list[str], y: np.ndarray, pred: np.ndarray, teste: np.ndarray) -> dict:
    acertos = (y == pred).astype(float)
    comprimentos = np.array([len(textos[i].split()) for i in teste])
    cortes = np.quantile(comprimentos, [0.25, 0.5, 0.75])
    faixas = np.digitize(comprimentos, cortes)
    por_comprimento = {}
    for faixa in range(4):
        mascara = faixas == faixa
        if mascara.any():
            por_comprimento[f"q{faixa + 1} (n={int(mascara.sum())})"] = {
                "acuracia": round(float(acertos[mascara].mean()), 3),
                "comprimento_medio": round(float(comprimentos[mascara].mean()), 1),
            }
    com_trabalho = np.array(
        [bool(detectar_sinais(textos[i]).get("trabalho")) for i in teste], dtype=bool
    )
    por_contexto = {}
    for rotulo, mascara in (("com_termos_de_trabalho", com_trabalho), ("sem_termos_de_trabalho", ~com_trabalho)):
        if mascara.any():
            por_contexto[rotulo] = {
                "n": int(mascara.sum()),
                "acuracia": round(float(acertos[mascara].mean()), 3),
            }
    return {
        "por_comprimento": por_comprimento,
        "por_contexto": por_contexto,
        "distribuicao_classes": {
            config.ROTULOS[c]: int(v) for c, v in enumerate(np.bincount(y, minlength=3))
        },
        "sem_demograficos": (
            "Os datasets nao trazem genero, raca/etnia, idade ou regiao; nao e possivel "
            "auditar vies demografico. Auditoria futura deve coletar metadados minimos."
        ),
    }


def generalizacao_externa(textos_cid: list[str], y_cid: np.ndarray, textos_conf: list[str], y_conf: np.ndarray) -> dict:
    """Treina apenas com o dataset CID-11 e avalia em outro corpus (confusao)."""
    treino, val, _ = dividir(y_cid, config.SEED)
    vetorizador = VetorizadorHashing(config.HASH_DIM)
    vetorizador.ajustar_idf([textos_cid[i] for i in treino])
    x_treino = vetorizador.transformar([textos_cid[i] for i in treino])
    x_val = vetorizador.transformar([textos_cid[i] for i in val])
    x_conf = vetorizador.transformar(textos_conf)
    modelo, _ = nn.treinar(x_treino, y_cid[treino], x_val, y_cid[val], epochs=60)
    pred = modelo.proba(x_conf).argmax(axis=1)
    metricas = nn.metricas(y_conf, pred)
    return {
        "treino": "dataset_cid11_burnout.csv (somente)",
        "avaliacao": "dataset_confusao_diagnostica.csv (rotulos harmonizados)",
        "metricas": metricas,
        "distribuicao_prevista": {
            config.ROTULOS[c]: int(v) for c, v in enumerate(np.bincount(pred, minlength=3))
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sem-externo", action="store_true")
    args = parser.parse_args()

    textos_cid, y_cid, _ = carregar_dataset(RAIZ / "data" / "bruto" / "dataset_cid11_burnout.csv")
    textos_conf, y_conf = carregar_confusao(RAIZ / "data" / "bruto" / "dataset_confusao_diagnostica.csv")
    textos = textos_cid + textos_conf
    y = np.concatenate([y_cid, y_conf])

    treino_cid, val_cid, teste_cid = dividir(y_cid, config.SEED)
    treino_conf, val_conf, teste_conf = dividir(y_conf, config.SEED + 1)
    desloc = len(textos_cid)
    treino = np.concatenate([treino_cid, treino_conf + desloc])
    teste = np.concatenate([teste_cid, teste_conf + desloc])

    modelo = nn.ModeloTriagem.carregar(config.MODELO_PATH)
    x_teste = modelo.vetorizador.transformar([textos[i] for i in teste])
    pred = modelo.mlp.proba(x_teste).argmax(axis=1)
    metricas_gerais = nn.metricas(y[teste], pred)

    dados = {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "modelo": modelo.versao,
        "metricas_teste": metricas_gerais,
        "vazamento": analise_vazamento(textos, treino, teste),
        "vies": analise_vies(textos, y[teste], pred, teste),
        "distribuicao_treino": {
            config.ROTULOS[c]: int(v) for c, v in enumerate(np.bincount(y[treino], minlength=3))
        },
    }
    if not args.sem_externo:
        dados["generalizacao_externa"] = generalizacao_externa(
            textos_cid, y_cid, textos_conf, y_conf
        )

    destino = RAIZ / "data" / "artifacts" / "avaliacao.json"
    destino.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    escrever_doc(dados)
    print(json.dumps(
        {
            "acuracia": metricas_gerais["acuracia"],
            "f1_macro": metricas_gerais["f1_macro"],
            "vazamento": dados["vazamento"]["proporcao"],
            "externo": dados.get("generalizacao_externa", {}).get("metricas", {}).get("acuracia"),
        },
        ensure_ascii=False,
        indent=2,
    ))


def escrever_doc(dados: dict) -> None:
    metricas = dados["metricas_teste"]
    externo = dados.get("generalizacao_externa")
    linhas_classes = "\n".join(
        f"| {classe} | {m['precisao']} | {m['recall']} | {m['f1']} | {m['suporte']} |"
        for classe, m in metricas["por_classe"].items()
    )
    texto = f"""# Avaliacao experimental - classificador de burnout

Gerado em {dados['gerado_em']} | Modelo `{dados['modelo']}`

## 1. Metricas no conjunto de teste

| Classe | Precisao | Recall | F1 | Suporte |
| --- | ---: | ---: | ---: | ---: |
{linhas_classes}

- Acuracia: **{metricas['acuracia']}**
- F1 macro: **{metricas['f1_macro']}**
- Matriz de confusao: `{metricas['matriz_confusao']}`

## 2. Vazamento de template

- Testes com n-grama de 8 palavras presente no treino: **{dados['vazamento']['proporcao'] * 100:.0f}%**
  ({dados['vazamento']['com_ngrama_comum_8']}/{dados['vazamento']['n_teste']})
- Os datasets do projeto foram gerados a partir de molduras de frase repetidas. Isso
  explica a acuracia proxima de 100% e significa que as metricas internas **nao estimam**
  desempenho em relatos reais.

## 3. Generalizacao externa

{_bloco_externo(externo)}

## 4. Vies e robustez

### 4.1 Comprimento do relato

{_tabela_vies(dados['vies']['por_comprimento'], 'acuracia')}

### 4.2 Presenca de termos ocupacionais

{_tabela_vies(dados['vies']['por_contexto'], 'acuracia')}

### 4.3 Vies demografico

{dados['vies']['sem_demograficos']}

## 5. Conclusao

O classificador e um **demonstrador tecnologico**. A triagem final do MVP combina o
modelo (peso 0,40), a recuperacao de casos semelhantes (0,25) e regras lexicais de
criterios CID-11 (0,35), justamente para reduzir a dependencia de um modelo treinado em
dados sinteticos. Antes de uso assistencial, e necessario re-treinar com relatos reais
anonimizados, validar com psicologos e repetir esta avaliacao.
"""
    (RAIZ / "docs" / "avaliacao_modelo.md").write_text(texto, encoding="utf-8")


def _bloco_externo(externo: dict | None) -> str:
    if not externo:
        return "_Avaliacao externa nao executada._"
    metricas = externo["metricas"]
    return (
        f"- Treino: {externo['treino']}\n"
        f"- Avaliacao: {externo['avaliacao']}\n"
        f"- Acuracia: **{metricas['acuracia']}** | F1 macro: **{metricas['f1_macro']}**\n"
        f"- Distribuicao prevista: `{externo['distribuicao_prevista']}`\n\n"
        "A queda de desempenho em corpus com linguagem diferente confirma que o modelo "
        "aprendeu molduras do dataset de treino, nao o construto clinico."
    )


def _tabela_vies(dados: dict, coluna: str) -> str:
    linhas = ["| Faixa | N | Acuracia |", "| --- | ---: | ---: |"]
    for faixa, valores in dados.items():
        n = valores.get("n")
        if n is None:
            n = f"~{valores.get('comprimento_medio', '-')} palavras"
        linhas.append(f"| {faixa} | {n} | {valores.get(coluna)} |")
    return "\n".join(linhas)


if __name__ == "__main__":
    main()
