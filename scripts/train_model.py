"""Treina o MLP de triagem, avalia e versiona o artefato (pipeline MLOps local).

Uso:
    python scripts/train_model.py [--epochs N] [--seed N]

Saidas em data/artifacts:
    modelo_burnout.npz, metrics.json, run.json, registry.json, modelo_card.md
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from perai import config, nn  # noqa: E402
from perai.texto import normalizar  # noqa: E402
from perai.texto import VetorizadorHashing  # noqa: E402


def carregar_dataset(caminho: Path) -> tuple[list[str], np.ndarray, list[str]]:
    with caminho.open(encoding="utf-8-sig", newline="") as fh:
        linhas = list(csv.DictReader(fh))
    textos, rotulos = [], []
    for linha in linhas:
        texto = linha["texto"].strip()
        rotulo = linha["rotulo (sim/nao/ambiguo)"].strip()
        if not texto or rotulo not in config.ROTULOS:
            continue
        textos.append(texto)
        rotulos.append(config.ROTULOS.index(rotulo))
    return textos, np.array(rotulos, dtype=np.int64), rotulos


MAPA_CONFUSAO = {"sim": "sim", "nao": "nao", "inconclusivo": "ambiguo"}


def carregar_confusao(caminho: Path) -> tuple[list[str], np.ndarray]:
    """Relatos do dataset de confusao diagnostica com rotulos harmonizados.

    O dataset usa `possibilidade_burnout` (sim/nao/inconclusivo); mapeamos para
    as mesmas classes do classificador para ampliar a variedade de linguagem.
    """
    with caminho.open(encoding="utf-8-sig", newline="") as fh:
        linhas = list(csv.DictReader(fh))
    textos, rotulos = [], []
    for linha in linhas:
        texto = linha["relato"].strip()
        chave = normalizar(linha["possibilidade_burnout"]).strip()
        rotulo = MAPA_CONFUSAO.get(chave)
        if texto and rotulo:
            textos.append(texto)
            rotulos.append(config.ROTULOS.index(rotulo))
    return textos, np.array(rotulos, dtype=np.int64)


def dividir(y: np.ndarray, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    indices = {c: rng.permutation(np.where(y == c)[0]) for c in np.unique(y)}
    treino, val, teste = [], [], []
    for classe, idx in indices.items():
        n = len(idx)
        n_teste = max(int(round(n * config.TESTE_FRACAO)), 1)
        n_val = max(int(round(n * config.VAL_FRACAO)), 1)
        teste.extend(idx[:n_teste])
        val.extend(idx[n_teste : n_teste + n_val])
        treino.extend(idx[n_teste + n_val :])
    return np.array(treino), np.array(val), np.array(teste)


def commit_git() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        ).stdout.strip() or "sem-commit"
    except Exception:  # noqa: BLE001
        return "sem-git"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=config.MLP_EPOCHS)
    parser.add_argument("--seed", type=int, default=config.SEED)
    parser.add_argument("--sem-confusao", action="store_true", help="Treinar apenas com o dataset CID-11")
    args = parser.parse_args()
    config.SEED = args.seed

    dataset = RAIZ / "data" / "bruto" / "dataset_cid11_burnout.csv"
    if not dataset.exists():
        raise SystemExit("Dataset ausente. Rode primeiro: python scripts/build_kb.py")
    textos_cid, y_cid, _ = carregar_dataset(dataset)
    treino_cid, val_cid, teste_cid = dividir(y_cid, args.seed)

    confusao_path = RAIZ / "data" / "bruto" / "dataset_confusao_diagnostica.csv"
    if args.sem_confusao or not confusao_path.exists():
        textos_conf, y_conf = [], np.array([], dtype=np.int64)
        treino_conf = val_conf = teste_conf = np.array([], dtype=np.int64)
    else:
        textos_conf, y_conf = carregar_confusao(confusao_path)
        treino_conf, val_conf, teste_conf = dividir(y_conf, args.seed + 1)

    textos = textos_cid + textos_conf
    y = np.concatenate([y_cid, y_conf]) if len(y_conf) else y_cid
    desloc = len(textos_cid)
    treino = np.concatenate([treino_cid, treino_conf + desloc])
    val = np.concatenate([val_cid, val_conf + desloc])
    teste = np.concatenate([teste_cid, teste_conf + desloc])

    vetorizador = VetorizadorHashing(config.HASH_DIM)
    vetorizador.ajustar_idf([textos[i] for i in treino])
    x_treino = vetorizador.transformar([textos[i] for i in treino])
    x_val = vetorizador.transformar([textos[i] for i in val])
    x_teste = vetorizador.transformar([textos[i] for i in teste])

    modelo, historico = nn.treinar(
        x_treino,
        y[treino],
        x_val,
        y[val],
        epochs=args.epochs,
    )
    modelo_pkg = nn.ModeloTriagem(vetorizador)
    modelo_pkg.mlp = modelo
    modelo_pkg.versao = datetime.now(timezone.utc).strftime("mlp-%Y%m%d-%H%M")

    proba_teste = modelo.proba(x_teste)
    pred_teste = proba_teste.argmax(axis=1)
    metricas_teste = nn.metricas(y[teste], pred_teste)
    y_cid_teste = y[teste][: len(teste_cid)]
    metricas_cid = nn.metricas(y_cid_teste, pred_teste[: len(teste_cid)])
    metricas_conf = (
        nn.metricas(y[teste][len(teste_cid) :], pred_teste[len(teste_cid) :])
        if len(teste_conf)
        else None
    )
    proba_treino = modelo.proba(x_treino)
    metricas_treino = nn.metricas(y[treino], proba_treino.argmax(axis=1))
    proba_val = modelo.proba(x_val)
    metricas_val = nn.metricas(y[val], proba_val.argmax(axis=1))

    confianca = proba_teste.max(axis=1)
    acerto = (pred_teste == y[teste]).astype(float)
    calibracao = []
    for inicio in (0.3, 0.5, 0.7, 0.9):
        faixa = (confianca >= inicio) & (confianca < inicio + 0.2)
        if faixa.any():
            calibracao.append(
                {
                    "faixa_confianca": f"{inicio:.1f}-{inicio + 0.2:.1f}",
                    "n": int(faixa.sum()),
                    "acuracia": round(float(acerto[faixa].mean()), 3),
                }
            )

    metrics = {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "modelo": modelo_pkg.versao,
        "seed": args.seed,
        "n": {"treino": int(len(treino)), "val": int(len(val)), "teste": int(len(teste))},
        "epochs_executados": len(historico["loss"]),
        "melhor_epoca": historico["melhor_epoca"],
        "treino": metricas_treino,
        "validacao": metricas_val,
        "teste": metricas_teste,
        "teste_cid11": metricas_cid,
        "teste_confusao": metricas_conf,
        "n_treino_por_dataset": {
            "cid11": int(len(treino_cid)),
            "confusao": int(len(treino_conf)),
        },
        "calibracao": calibracao,
        "baseline_maioria": round(float(np.bincount(y[teste], minlength=3).max() / len(teste)), 4),
        "historico": {k: [round(float(v), 4) for v in vals] for k, vals in historico.items() if k != "melhor_epoca"},
    }

    artefatos = RAIZ / "data" / "artifacts"
    artefatos.mkdir(parents=True, exist_ok=True)
    modelo_pkg.salvar(
        config.MODELO_PATH,
        extra={
            "seed": args.seed,
            "gerado_em": metrics["gerado_em"],
            "metricas_teste": metricas_teste,
            "n_treino": int(len(treino)),
        },
    )
    (artefatos / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    import hashlib

    run = {
        "id": f"run-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "modelo": modelo_pkg.versao,
        "git_commit": commit_git(),
        "seed": args.seed,
        "hiperparametros": {
            "dim": config.HASH_DIM,
            "ocultas": list(config.MLP_HIDDEN),
            "epochs": args.epochs,
            "lr": config.MLP_LR,
            "l2": config.MLP_L2,
        },
        "dataset": {
            "arquivo": dataset.name,
            "sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        },
        "artefato": {
            "arquivo": config.MODELO_PATH.name,
            "sha256": hashlib.sha256(config.MODELO_PATH.read_bytes()).hexdigest(),
            "versao": modelo_pkg.versao,
        },
        "metricas_teste": metricas_teste,
    }
    (artefatos / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")

    registro = []
    if config.REGISTRY_PATH.exists():
        registro = json.loads(config.REGISTRY_PATH.read_text(encoding="utf-8"))
    registro.append(
        {
            "versao": modelo_pkg.versao,
            "run": run["id"],
            "artefato_sha256_prefixo": run["artefato"]["sha256"][:12],
            "acuracia_teste": metricas_teste["acuracia"],
            "f1_macro_teste": metricas_teste["f1_macro"],
            "promovido": False,
        }
    )
    config.REGISTRY_PATH.write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")

    escrever_modelo_card(modelo_pkg.versao, args, metrics, run)
    print(json.dumps({"versao": modelo_pkg.versao, "teste": metricas_teste, "baseline": metrics["baseline_maioria"]}, ensure_ascii=False, indent=2))


def escrever_modelo_card(versao: str, args, metrics: dict, run: dict) -> None:
    externo = ""
    avaliacao = RAIZ / "data" / "artifacts" / "avaliacao.json"
    if avaliacao.exists():
        dados = json.loads(avaliacao.read_text(encoding="utf-8"))
        met = (dados.get("generalizacao_externa") or {}).get("metricas")
        if met:
            externo = (
                f"\n## Generalizacao externa\n\n- Treino apenas com CID-11, avaliacao no corpus de confusao: "
                f"acuracia {met['acuracia']}, F1 macro {met['f1_macro']}.\n"
                f"- Vazamento de template: {dados['vazamento']['proporcao'] * 100:.0f}% dos relatos de teste "
                "compartilham n-grama de 8 palavras com o treino.\n"
            )
    card = f"""# Modelo card - classificador de compatibilidade com burnout

## Identificacao
- Versao: `{versao}` | Run: `{run['id']}` | Commit: `{run['git_commit']}`
- Tipo: MLP (NumPy) sobre vetorizacao por hashing de unigramas/bigramas
- Tarefa: classificar relato como `sim`, `nao` ou `ambiguo` quanto a compatibilidade
  com a suspeita de burnout em contexto ocupacional (CID-11 QD85)
- Uso pretendido: apoio a triagem por psicologo(a); nunca decisao autonoma

## Dados
- `dataset_cid11_burnout.csv` (3000 relatos sinteticos, rotulos sim/nao/ambiguo)
- SHA-256: `{run['dataset']['sha256']}`
- Divisao estratificada: treino {metrics['n']['treino']}, validacao {metrics['n']['val']}, teste {metrics['n']['teste']}

## Metricas (teste)
- Acuracia: {metrics['teste']['acuracia']} | F1 macro: {metrics['teste']['f1_macro']}
- Baseline (classe majoritaria): {metrics['baseline_maioria']}
- Melhor epoca (early stopping): {metrics['melhor_epoca']}

## Limitacoes
- Rotulos sinteticos: nao substituem dados clinicos reais nem validacao psicometrica.
- Sem pontos de corte clinicos validados para BAT/CBI-Br; faixas sao descritivas.
- Risco de vies de linguagem/regiao e de sobreajuste a padroes do dataset.
- Nao avalia risco suicida: esse fluxo usa regras + base de risco (com revisao humana).
- Nao ha calibracao formal (calibracao empirica reportada em metrics.json).

## Etica e governanca
- Saida sempre acompanhada de probabilidades, tokens explicativos e fontes.
- Revisao humana obrigatoria; registro de auditoria por caso.
- Dados sensiveis: consentimento obrigatorio, identificadores recusados e identificacao
  apenas por codigos de paciente/psicologo (LGPD art. 11).
{externo}"""
    (RAIZ / "docs" / "modelo_card.md").write_text(card, encoding="utf-8")


if __name__ == "__main__":
    main()
