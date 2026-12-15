"""Cadastro e login do psicologo: codigo + senha (hash PBKDF2 + salt).

Apenas o codigo pseudonimo e a senha (armazenada como hash) sao guardados. Nao
ha nome, e-mail, CPF ou telefone do profissional. Sessoes ficam em memoria.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .privacidade import validar_codigo

ITERACOES = 260_000


class CodigoJaExiste(ValueError):
    """O codigo de psicologo ja possui cadastro."""


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hash_senha(senha: str, salt: bytes, iteracoes: int = ITERACOES) -> str:
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), salt, iteracoes).hex()


class Credenciais:
    """Cadastro local de psicologos: codigo -> salt + hash da senha."""

    def __init__(self, caminho: Path | None = None) -> None:
        self.caminho = Path(caminho or config.CREDENCIAIS_PATH)

    def _carregar(self) -> dict:
        if not self.caminho.exists():
            return {"psicologos": {}}
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Arquivo de credenciais invalido: {self.caminho}") from exc
        dados.setdefault("psicologos", {})
        return dados

    def _salvar(self, dados: dict) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        temporario.replace(self.caminho)

    def existe(self, codigo: str) -> bool:
        return codigo in self._carregar()["psicologos"]

    def registrar(self, codigo: str, senha: str) -> str:
        codigo = validar_codigo("codigo_psicologo", codigo)
        self._validar_senha(senha)
        dados = self._carregar()
        if codigo in dados["psicologos"]:
            raise CodigoJaExiste("Este codigo de psicologo ja esta cadastrado. Entre com sua senha.")
        salt = secrets.token_bytes(16)
        dados["psicologos"][codigo] = {
            "salt": salt.hex(),
            "hash": hash_senha(senha, salt),
            "iteracoes": ITERACOES,
            "criado_em": _agora(),
        }
        self._salvar(dados)
        return codigo

    def autenticar(self, codigo: str, senha: str) -> bool:
        dados = self._carregar()
        registro = dados["psicologos"].get(codigo)
        if registro is None:
            # Calcula um hash descartavel para reduzir diferenca de tempo.
            hash_senha(senha, secrets.token_bytes(16))
            return False
        salt = bytes.fromhex(registro["salt"])
        iteracoes = int(registro.get("iteracoes", ITERACOES))
        calculado = hash_senha(senha, salt, iteracoes)
        return hmac.compare_digest(calculado, registro["hash"])

    def total(self) -> int:
        return len(self._carregar()["psicologos"])

    @staticmethod
    def _validar_senha(senha: str) -> None:
        if not senha or not senha.strip():
            raise ValueError(f"Informe uma senha com pelo menos {config.SENHA_MIN} caracteres.")
        if len(senha) < config.SENHA_MIN:
            raise ValueError(f"A senha deve ter pelo menos {config.SENHA_MIN} caracteres.")
        if len(senha) > config.SENHA_MAX:
            raise ValueError(f"A senha deve ter no maximo {config.SENHA_MAX} caracteres.")


class Sessoes:
    """Sessoes em memoria (single-process) com expiracao."""

    def __init__(self, ttl_horas: int | None = None) -> None:
        self.ttl = (ttl_horas or config.SESSAO_TTL_HORAS) * 3600
        self._sessoes: dict[str, dict] = {}

    def criar(self, codigo: str) -> str:
        self._expirar()
        token = secrets.token_urlsafe(32)
        self._sessoes[token] = {"codigo": codigo, "expira_em": time.time() + self.ttl}
        return token

    def obter(self, token: str | None) -> str | None:
        if not token:
            return None
        self._expirar()
        sessao = self._sessoes.get(token)
        return sessao["codigo"] if sessao else None

    def encerrar(self, token: str | None) -> None:
        if token:
            self._sessoes.pop(token, None)

    def _expirar(self) -> None:
        agora = time.time()
        expiradas = [t for t, s in self._sessoes.items() if s["expira_em"] <= agora]
        for token in expiradas:
            del self._sessoes[token]


class Limitador:
    """Limita tentativas de login por codigo (protecao contra forca bruta)."""

    def __init__(self, max_tentativas: int | None = None, janela_s: int | None = None) -> None:
        self.max = max_tentativas or config.MAX_TENTATIVAS_LOGIN
        self.janela = janela_s or config.JANELA_TENTATIVAS_S
        self._falhas: dict[str, list[float]] = {}

    def bloqueado(self, chave: str) -> bool:
        agora = time.time()
        recentes = [t for t in self._falhas.get(chave, []) if agora - t < self.janela]
        self._falhas[chave] = recentes
        return len(recentes) >= self.max

    def falha(self, chave: str) -> None:
        self._falhas.setdefault(chave, []).append(time.time())

    def limpar(self, chave: str) -> None:
        self._falhas.pop(chave, None)


CREDENCIAIS = Credenciais()
SESSOES = Sessoes()
LIMITADOR = Limitador()
