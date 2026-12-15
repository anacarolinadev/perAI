"""Cliente de LLM opcional com fallback deterministico (offline).

O LLM e usado apenas para redigir texto de apoio; as decisoes (triagem, risco,
escores) sao tomadas por modelo/regras, permanecendo auditaveis.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import config, monitor


@dataclass
class RespostaLLM:
    texto: str
    provedor: str
    modelo: str
    origem: str
    latencia_ms: float
    tokens_estimados: int
    custo_usd: float
    erro: str | None = None

    def para_dict(self) -> dict:
        return {
            "provedor": self.provedor,
            "modelo": self.modelo,
            "origem": self.origem,
            "latencia_ms": round(self.latencia_ms, 1),
            "tokens_estimados": self.tokens_estimados,
            "custo_usd": round(self.custo_usd, 6),
            "erro": self.erro,
        }


def _estimar_tokens(texto: str) -> int:
    return max(1, len(re.findall(r"\S+", texto)) * 4 // 3)


class ClienteLLM:
    def __init__(
        self,
        provedor: str | None = None,
        modelo: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.provedor = (provedor or config.LLM_PROVIDER).lower()
        self.modelo = modelo or config.LLM_MODEL
        self.base_url = (base_url or config.LLM_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else config.LLM_API_KEY
        self.timeout = timeout or config.LLM_TIMEOUT
        self.ultima_falha: str | None = None

    def disponivel(self) -> bool:
        if self.provedor == "offline":
            return False
        if self.provedor == "openai":
            return bool(self.api_key)
        if self.provedor == "ollama":
            return self._modelo_presente()
        return bool(self.api_key) or self._modelo_presente()

    def _modelos_ollama(self) -> list[str]:
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=1.5) as resposta:
                dados = json.loads(resposta.read().decode("utf-8"))
            return [m.get("name", "") for m in dados.get("models", [])]
        except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
            return []

    def _modelo_presente(self) -> bool:
        nome = self.modelo.lower()
        return any(
            instalado.lower() == nome or instalado.lower().startswith(nome + "-")
            for instalado in self._modelos_ollama()
        )

    def gerar(self, sistema: str, usuario: str) -> RespostaLLM:
        inicio = time.perf_counter()
        provedores = [self.provedor] if self.provedor != "auto" else ["ollama", "openai"]
        for provedor in provedores:
            try:
                if provedor == "ollama":
                    if not self._modelo_presente():
                        raise RuntimeError(
                            f"modelo {self.modelo} nao instalado (ollama pull {self.modelo})"
                        )
                    texto = self._ollama(sistema, usuario)
                elif provedor == "openai":
                    if not self.api_key:
                        continue
                    texto = self._openai(sistema, usuario)
                else:
                    continue
            except Exception as exc:  # noqa: BLE001 - degradar para offline
                self.ultima_falha = f"{provedor}: {exc}"
                monitor.inc("llm_erros")
                continue
            latencia = (time.perf_counter() - inicio) * 1000
            tokens = _estimar_tokens(sistema + usuario + texto)
            custo = tokens / 1000 * config.CUSTO_POR_1K_TOKENS
            monitor.inc("llm_chamadas")
            monitor.inc("llm_tokens", tokens)
            monitor.inc("llm_custo_usd", custo)
            monitor.observar("llm_latencia_ms", latencia)
            return RespostaLLM(texto.strip(), provedor, self.modelo, "llm", latencia, tokens, custo)

        latencia = (time.perf_counter() - inicio) * 1000
        monitor.inc("llm_fallback")
        return RespostaLLM(
            texto="",
            provedor="offline",
            modelo="template-deterministico",
            origem="template",
            latencia_ms=latencia,
            tokens_estimados=0,
            custo_usd=0.0,
            erro=self.ultima_falha,
        )

    def _ollama(self, sistema: str, usuario: str) -> str:
        dados = _post_json(
            f"{self.base_url}/api/generate",
            {
                "model": self.modelo,
                "system": sistema,
                "prompt": usuario,
                "stream": False,
                "think": False,
                "options": {"temperature": 0.2, "num_predict": config.LLM_MAX_TOKENS},
            },
            self.timeout,
        )
        return dados.get("response", "")

    def _openai(self, sistema: str, usuario: str) -> str:
        cabecalhos = {"Authorization": f"Bearer {self.api_key}"}
        dados = _post_json(
            f"{self.base_url}/v1/chat/completions",
            {
                "model": self.modelo,
                "messages": [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": usuario},
                ],
                "temperature": 0.2,
                "max_tokens": config.LLM_MAX_TOKENS,
            },
            self.timeout,
            cabecalhos,
        )
        return dados["choices"][0]["message"]["content"]


def _post_json(url: str, payload: dict, timeout: float, cabecalhos: dict | None = None) -> dict:
    corpo = json.dumps(payload).encode("utf-8")
    requisicao = urllib.request.Request(
        url,
        data=corpo,
        headers={"Content-Type": "application/json", **(cabecalhos or {})},
        method="POST",
    )
    with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def disponivel() -> bool:
    return ClienteLLM().disponivel()


def status() -> dict:
    cliente = ClienteLLM()
    modelos = cliente._modelos_ollama() if cliente.provedor in ("ollama", "auto") else []
    return {
        "provedor_config": cliente.provedor,
        "modelo": cliente.modelo,
        "base_url": cliente.base_url,
        "disponivel": cliente.disponivel(),
        "modelo_presente": cliente._modelo_presente() if modelos else False,
        "modelos_instalados": modelos,
        "fallback": "template deterministico",
    }
