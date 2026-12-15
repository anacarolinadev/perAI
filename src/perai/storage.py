"""Persistencia de casos: disco (opt-in) ou memoria (padrao, sem retencao)."""

from __future__ import annotations

import copy
import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def novo_id() -> str:
    return f"caso-{uuid.uuid4().hex[:10]}"


def hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


class Armazenamento:
    """Caso persistido em disco (modo com retencao, opt-in via PERAI_PERSISTIR=1)."""

    modo = "disco"

    def __init__(self, diretorio: Path | None = None, auditoria: Path | None = None) -> None:
        self.diretorio = Path(diretorio or config.CASOS_DIR)
        self.diretorio.mkdir(parents=True, exist_ok=True)
        self.auditoria = Path(auditoria or config.AUDITORIA)
        self.auditoria.parent.mkdir(parents=True, exist_ok=True)

    def _caminho(self, caso_id: str) -> Path:
        return self.diretorio / f"{caso_id}.json"

    def salvar(self, caso: dict) -> None:
        caso.setdefault("atualizado_em", _agora())
        self._caminho(caso["id"]).write_text(
            json.dumps(caso, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.auditar(caso["id"], "caso_salvo", {"etapa": caso.get("etapa")})

    def carregar(self, caso_id: str) -> dict | None:
        caminho = self._caminho(caso_id)
        if not caminho.exists():
            return None
        return json.loads(caminho.read_text(encoding="utf-8"))

    def listar(self, limite: int = 50, codigo_psicologo: str | None = None) -> list[dict]:
        arquivos = sorted(
            self.diretorio.glob("caso-*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        itens = []
        for arquivo in arquivos[:limite]:
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if codigo_psicologo and dados.get("codigo_psicologo") != codigo_psicologo:
                continue
            itens.append(_resumo(dados))
        return itens

    def auditar(self, caso_id: str, evento: str, detalhes: dict | None = None) -> None:
        with self.auditoria.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(_registro(caso_id, evento, detalhes), ensure_ascii=False) + "\n")

    def remover(self, caso_id: str) -> bool:
        caminho = self._caminho(caso_id)
        if not caminho.exists():
            return False
        caminho.unlink()
        self.auditar(caso_id, "caso_removido", {})
        return True

    def buscar_por_token(self, token: str) -> dict | None:
        if not token:
            return None
        for arquivo in self.diretorio.glob("caso-*.json"):
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if (dados.get("convite") or {}).get("token") == token:
                return dados
        return None

    def total(self) -> int:
        return sum(1 for _ in self.diretorio.glob("caso-*.json"))


class ArmazenamentoMemoria:
    """Modo sem retencao: os casos vivem apenas no processo e somem ao reiniciar.

    Nenhum conteudo clinico e gravado em disco. A trilha de auditoria tambem fica
    em memoria e e descartada com o processo.
    """

    modo = "memoria"

    def __init__(self) -> None:
        self._casos: dict[str, dict] = {}
        self._auditoria: list[dict] = []

    def salvar(self, caso: dict) -> None:
        caso.setdefault("atualizado_em", _agora())
        self._casos[caso["id"]] = copy.deepcopy(caso)
        self.auditar(caso["id"], "caso_salvo", {"etapa": caso.get("etapa")})

    def carregar(self, caso_id: str) -> dict | None:
        caso = self._casos.get(caso_id)
        return copy.deepcopy(caso) if caso is not None else None

    def listar(self, limite: int = 50, codigo_psicologo: str | None = None) -> list[dict]:
        casos = self._casos.values()
        if codigo_psicologo:
            casos = [c for c in casos if c.get("codigo_psicologo") == codigo_psicologo]
        ordenados = sorted(
            casos,
            key=lambda c: c.get("atualizado_em", ""),
            reverse=True,
        )
        return [_resumo(c) for c in ordenados[:limite]]

    def auditar(self, caso_id: str, evento: str, detalhes: dict | None = None) -> None:
        self._auditoria.append(_registro(caso_id, evento, detalhes))
        if len(self._auditoria) > 2000:
            del self._auditoria[:500]

    def remover(self, caso_id: str) -> bool:
        if caso_id not in self._casos:
            return False
        del self._casos[caso_id]
        self.auditar(caso_id, "caso_removido", {})
        return True

    def buscar_por_token(self, token: str) -> dict | None:
        if not token:
            return None
        for caso in self._casos.values():
            if (caso.get("convite") or {}).get("token") == token:
                return copy.deepcopy(caso)
        return None

    def total(self) -> int:
        return len(self._casos)

    def auditoria(self) -> list[dict]:
        return copy.deepcopy(self._auditoria)


def _resumo(dados: dict) -> dict:
    triagem = dados.get("triagem") or {}
    return {
        "id": dados.get("id"),
        "criado_em": dados.get("criado_em"),
        "etapa": dados.get("etapa"),
        "decisao": triagem.get("decisao"),
        "suspeita_burnout": triagem.get("suspeita_burnout"),
    }


def _registro(caso_id: str, evento: str, detalhes: dict | None) -> dict:
    return {"ts": _agora(), "caso_id": caso_id, "evento": evento, "detalhes": detalhes or {}}


def criar_armazenamento(persistir: bool | None = None) -> Armazenamento | ArmazenamentoMemoria:
    """Cria o armazenamento conforme configuracao (padrao: sem retencao)."""
    if persistir is None:
        persistir = config.PERSISTIR
    return Armazenamento() if persistir else ArmazenamentoMemoria()


def versionar_dados(caminhos: list[Path]) -> dict:
    manifesto = {"gerado_em": _agora(), "arquivos": []}
    for caminho in caminhos:
        caminho = Path(caminho)
        if caminho.exists():
            manifesto["arquivos"].append(
                {
                    "arquivo": caminho.name,
                    "sha256": hashlib.sha256(caminho.read_bytes()).hexdigest(),
                    "bytes": caminho.stat().st_size,
                }
            )
    return manifesto


def log_jsonl(caminho: Path, registro: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": time.time(), **registro}, ensure_ascii=False) + "\n")
