"""Metricas operacionais em memoria (latencia, custo, volume, erros)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict

_lock = threading.Lock()
_inicio = time.time()
_contadores: dict[str, float] = defaultdict(float)
_histogramas: dict[str, list[float]] = defaultdict(list)


def inc(nome: str, valor: float = 1.0) -> None:
    with _lock:
        _contadores[nome] += valor


def observar(nome: str, valor: float) -> None:
    with _lock:
        _histogramas[nome].append(valor)
        if len(_histogramas[nome]) > 5000:
            del _histogramas[nome][:1000]


def resumo() -> dict:
    with _lock:
        dados = {
            "uptime_s": round(time.time() - _inicio, 1),
            "contadores": {k: round(v, 3) for k, v in sorted(_contadores.items())},
            "histogramas": {},
        }
        for nome, valores in _histogramas.items():
            if not valores:
                continue
            ordenados = sorted(valores)
            dados["histogramas"][nome] = {
                "n": len(valores),
                "media": round(sum(valores) / len(valores), 3),
                "p50": round(ordenados[len(ordenados) // 2], 3),
                "p95": round(ordenados[min(len(ordenados) - 1, int(len(ordenados) * 0.95))], 3),
                "max": round(ordenados[-1], 3),
            }
        return dados


def formato_prometheus() -> str:
    linhas = []
    with _lock:
        for nome, valor in _contadores.items():
            linhas.append(f"perai_{nome} {valor}")
        for nome, valores in _histogramas.items():
            if valores:
                linhas.append(f"perai_{nome}_count {len(valores)}")
                linhas.append(f"perai_{nome}_sum {sum(valores)}")
    return "\n".join(linhas) + "\n"
