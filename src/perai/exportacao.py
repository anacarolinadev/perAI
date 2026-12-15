"""Salvamento do PDF em uma pasta local, via servidor (contorna bloqueios do navegador).

Por seguranca, o destino precisa ficar dentro da pasta do usuario que executa o
servidor. O nome do arquivo e definido pelo sistema (nao pelo cliente).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import config
from .pdf_relatorio import gerar_pdf_relatorio

RAIZ = config.RAIZ.resolve()


def resolver_pasta(pasta: str) -> Path:
    base_usuario = Path.home().resolve()
    informada = (pasta or "").strip() or "data/relatorios"
    candidato = Path(informada).expanduser()
    if not candidato.is_absolute():
        no_projeto = informada == "." or informada.startswith(("data/", "data\\", "./", ".\\"))
        candidato = (RAIZ / candidato) if no_projeto else (base_usuario / candidato)
    resolvido = candidato.resolve()
    permitido = any(
        resolvido == base or base in resolvido.parents for base in (RAIZ, base_usuario)
    )
    if not permitido:
        raise ValueError(
            "Escolha uma pasta dentro do projeto (ex.: data/relatorios) ou da sua pasta de "
            "usuario (ex.: Downloads, Documentos, Desktop)."
        )
    return resolvido


def salvar_pdf(markdown: str, pasta: str, caso_id: str) -> Path:
    destino = resolver_pasta(pasta)
    destino.mkdir(parents=True, exist_ok=True)
    data = datetime.now().strftime("%Y%m%d")
    nome = f"perai-relatorio-{caso_id}-{data}.pdf"
    caminho = destino / nome
    caminho.write_bytes(gerar_pdf_relatorio(markdown))
    return caminho
