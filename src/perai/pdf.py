"""Extracao de texto de relatos em PDF, sem persistir o arquivo.

O PDF e lido em memoria, o texto e validado (identificadores) e o arquivo e
descartado. Nada do binario e gravado em disco.
"""

from __future__ import annotations

import io
import re

from . import config
from .privacidade import LIMITE_RELATO


def extrair_texto_pdf(conteudo: bytes, nome: str = "anexo.pdf") -> str:
    """Extrai e normaliza o texto de um PDF de relato clinico.

    Levanta ValueError para arquivo invalido, protegido, grande demais,
    com paginas demais ou sem texto (PDF escaneado).
    """
    if not conteudo:
        raise ValueError(f"Arquivo {nome} vazio.")
    if len(conteudo) > config.PDF_MAX_BYTES:
        limite_mb = config.PDF_MAX_BYTES // (1024 * 1024)
        raise ValueError(f"Arquivo {nome} excede {limite_mb} MB.")
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependencia declarada
        raise ValueError("Leitura de PDF indisponivel neste ambiente.") from exc

    try:
        leitor = PdfReader(io.BytesIO(conteudo))
        if leitor.is_encrypted:
            raise ValueError(f"Arquivo {nome} protegido por senha; remova a protecao e tente novamente.")
        if len(leitor.pages) > config.PDF_MAX_PAGINAS:
            raise ValueError(f"Arquivo {nome} tem mais de {config.PDF_MAX_PAGINAS} paginas.")
        partes = [(pagina.extract_text() or "") for pagina in leitor.pages]
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001 - PDF corrompido
        raise ValueError(f"Nao foi possivel ler o PDF {nome}. Envie um arquivo de texto valido.") from exc

    texto = "\n".join(partes)
    texto = texto.replace("\x00", " ")
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    if len(texto) < 15:
        raise ValueError(
            f"Arquivo {nome} sem texto legivel (PDF escaneado?). "
            "Envie um PDF com texto ou escreva o relato."
        )
    if len(texto) > LIMITE_RELATO:
        texto = texto[:LIMITE_RELATO]
    return texto
