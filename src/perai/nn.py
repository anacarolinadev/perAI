"""Rede neural simples (MLP em NumPy) para triagem de compatibilidade com burnout.

Duas camadas ocultas, ativacao ReLU, saida softmax com 3 classes
(sim / nao / ambiguo). Treino com Adam, regularizacao L2, pesos de classe e
early stopping. As explicacoes vem de oclusao de tokens (remover o token e
medir a variacao da probabilidade), o que mantem a justificativa auditavel.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import config
from .texto import VetorizadorHashing, normalizar, tokens


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    exp = np.exp(z)
    return exp / exp.sum(axis=1, keepdims=True)


def _relu(z: np.ndarray) -> np.ndarray:
    return np.maximum(0.0, z)


@dataclass
class MLP:
    dim: int
    ocultas: tuple[int, ...] = config.MLP_HIDDEN
    n_classes: int = len(config.ROTULOS)
    pesos: list[np.ndarray] = field(default_factory=list)
    vieses: list[np.ndarray] = field(default_factory=list)
    medias: np.ndarray | None = None
    desvios: np.ndarray | None = None

    def __post_init__(self) -> None:
        if self.pesos:
            return
        camadas = (self.dim, *self.ocultas, self.n_classes)
        rng = np.random.default_rng(config.SEED)
        for entrada, saida in zip(camadas, camadas[1:]):
            self.pesos.append(rng.normal(0, np.sqrt(2.0 / entrada), (entrada, saida)))
            self.vieses.append(np.zeros(saida))

    def propagar(self, x: np.ndarray) -> tuple[list[np.ndarray], np.ndarray]:
        ativacoes = [x]
        h = x
        for i, (w, b) in enumerate(zip(self.pesos, self.vieses)):
            h = h @ w + b
            if i < len(self.pesos) - 1:
                h = _relu(h)
            ativacoes.append(h)
        return ativacoes, _softmax(h)

    def proba(self, x: np.ndarray) -> np.ndarray:
        _, proba = self.propagar(x)
        return proba


def treinar(
    x: np.ndarray,
    y: np.ndarray,
    x_val: np.ndarray,
    y_val: np.ndarray,
    epochs: int = config.MLP_EPOCHS,
    lr: float = config.MLP_LR,
    l2: float = config.MLP_L2,
    paciencia: int = 30,
) -> tuple[MLP, dict]:
    modelo = MLP(dim=x.shape[1])
    rng = np.random.default_rng(config.SEED)
    pesos_classe = _pesos_classe(y)
    params = list(modelo.pesos) + list(modelo.vieses)
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    b1, b2, eps = 0.9, 0.999, 1e-8
    historico = {"loss": [], "val_loss": [], "val_acc": [], "val_f1": []}
    melhor = {"loss": float("inf"), "estado": None, "epoch": 0}
    sem_melhora = 0

    for epoca in range(1, epochs + 1):
        idx = rng.permutation(len(x))
        for ini in range(0, len(x), 64):
            lote = idx[ini : ini + 64]
            xb, yb = x[lote], y[lote]
            ativacoes, proba = modelo.propagar(xb)
            alvo = np.zeros_like(proba)
            alvo[np.arange(len(yb)), yb] = 1.0
            delta = (proba - alvo) * pesos_classe[yb][:, None] / len(lote)

            grads_w, grads_b = [None] * len(modelo.pesos), [None] * len(modelo.vieses)
            for camada in reversed(range(len(modelo.pesos))):
                grads_w[camada] = ativacoes[camada].T @ delta + l2 * modelo.pesos[camada]
                grads_b[camada] = delta.sum(axis=0)
                if camada > 0:
                    delta = (delta @ modelo.pesos[camada].T) * (ativacoes[camada] > 0)
            for i, g in enumerate(grads_w + grads_b):
                m[i] = b1 * m[i] + (1 - b1) * g
                v[i] = b2 * v[i] + (1 - b2) * (g * g)
                m_hat = m[i] / (1 - b1**epoca)
                v_hat = v[i] / (1 - b2**epoca)
                params[i] -= lr * m_hat / (np.sqrt(v_hat) + eps)

        proba_treino = modelo.proba(x)
        loss_treino = _entropia(y, proba_treino, pesos_classe)
        proba_val = modelo.proba(x_val)
        loss_val = _entropia(y_val, proba_val, _pesos_classe(y_val))
        acc_val = float((proba_val.argmax(axis=1) == y_val).mean())
        f1_val = f1_macro(y_val, proba_val.argmax(axis=1))
        historico["loss"].append(loss_treino)
        historico["val_loss"].append(loss_val)
        historico["val_acc"].append(acc_val)
        historico["val_f1"].append(f1_val)

        if loss_val < melhor["loss"] - 1e-4:
            melhor = {
                "loss": loss_val,
                "estado": ([w.copy() for w in modelo.pesos], [b.copy() for b in modelo.vieses]),
                "epoch": epoca,
            }
            sem_melhora = 0
        else:
            sem_melhora += 1
            if sem_melhora >= paciencia:
                break

    if melhor["estado"] is not None:
        modelo.pesos, modelo.vieses = melhor["estado"]
    historico["melhor_epoca"] = melhor["epoch"]
    return modelo, historico


def _pesos_classe(y: np.ndarray) -> np.ndarray:
    contagem = np.bincount(y, minlength=len(config.ROTULOS)).astype(float)
    contagem[contagem == 0] = 1.0
    pesos = len(y) / (len(config.ROTULOS) * contagem)
    return pesos / pesos.mean()


def _entropia(y: np.ndarray, proba: np.ndarray, pesos: np.ndarray) -> float:
    proba = np.clip(proba, 1e-9, 1.0)
    perda = -np.log(proba[np.arange(len(y)), y])
    return float((perda * pesos[y]).mean())


def f1_macro(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    f1s = []
    for classe in np.unique(y_true):
        tp = int(((y_pred == classe) & (y_true == classe)).sum())
        fp = int(((y_pred == classe) & (y_true != classe)).sum())
        fn = int(((y_pred != classe) & (y_true == classe)).sum())
        precisao = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0)
    return float(np.mean(f1s))


def metricas(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    classes = list(range(len(config.ROTULOS)))
    matriz = np.zeros((len(classes), len(classes)), dtype=int)
    for t, p in zip(y_true, y_pred):
        matriz[int(t), int(p)] += 1
    por_classe = {}
    for c in classes:
        tp = int(matriz[c, c])
        fp = int(matriz[:, c].sum() - tp)
        fn = int(matriz[c, :].sum() - tp)
        precisao = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0
        por_classe[config.ROTULOS[c]] = {
            "precisao": round(precisao, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "suporte": int(matriz[c, :].sum()),
        }
    return {
        "acuracia": round(float((y_true == y_pred).mean()), 4),
        "f1_macro": round(f1_macro(y_true, y_pred), 4),
        "por_classe": por_classe,
        "matriz_confusao": matriz.tolist(),
        "rotulos": list(config.ROTULOS),
    }


class ModeloTriagem:
    """Empacota vetorizador + MLP + explicacao por oclusao."""

    def __init__(self, vetorizador: VetorizadorHashing | None = None) -> None:
        self.vetorizador = vetorizador or VetorizadorHashing(config.HASH_DIM)
        self.mlp: MLP | None = None
        self.versao = "nao-treinado"

    def prever(self, texto: str) -> dict:
        if self.mlp is None:
            raise RuntimeError("Modelo nao carregado/treinado.")
        x = self.vetorizador.transformar([texto])
        proba = self.mlp.proba(x)[0]
        ordem = int(proba.argmax())
        return {
            "rotulo": config.ROTULOS[ordem],
            "probabilidades": {r: round(float(p), 4) for r, p in zip(config.ROTULOS, proba)},
            "confianca": round(float(proba[ordem]), 4),
        }

    def explicar(self, texto: str, top_k: int = 8) -> list[dict]:
        """Contribuicao de cada token por oclusao (variacao da prob. da classe prevista)."""
        if self.mlp is None:
            return []
        base = self.prever(texto)["probabilidades"]
        classe = max(base, key=base.get)
        base_p = base[classe]
        unicos = []
        for t in tokens(texto):
            if t not in unicos:
                unicos.append(t)
        contribuicoes = []
        tk = tokens(texto)
        for alvo in unicos:
            restante = " ".join(t for t in tk if t != alvo)
            p = self.prever(restante)["probabilidades"][classe]
            contribuicoes.append({"token": alvo, "delta": round(float(base_p - p), 5)})
        contribuicoes.sort(key=lambda d: abs(d["delta"]), reverse=True)
        return contribuicoes[:top_k]

    def salvar(self, caminho: Path, extra: dict | None = None) -> None:
        if self.mlp is None:
            raise RuntimeError("Nada para salvar.")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "dim": self.mlp.dim,
            "ocultas": list(self.mlp.ocultas),
            "pesos": [w.tolist() for w in self.mlp.pesos],
            "vieses": [b.tolist() for b in self.mlp.vieses],
            "idf": self.vetorizador.idf.tolist(),
            "versao": self.versao,
            "extra": extra or {},
            "rotulos": list(config.ROTULOS),
        }
        caminho.write_text(json.dumps(payload), encoding="utf-8")

    @classmethod
    def carregar(cls, caminho: Path) -> "ModeloTriagem":
        payload = json.loads(Path(caminho).read_text(encoding="utf-8"))
        vetorizador = VetorizadorHashing(payload["dim"])
        vetorizador.idf = np.array(payload["idf"], dtype=np.float64)
        modelo = cls(vetorizador)
        modelo.mlp = MLP(dim=payload["dim"], ocultas=tuple(payload["ocultas"]))
        modelo.mlp.pesos = [np.array(w) for w in payload["pesos"]]
        modelo.mlp.vieses = [np.array(b) for b in payload["vieses"]]
        modelo.versao = payload.get("versao", "desconhecida")
        modelo.extra = payload.get("extra", {})
        return modelo
