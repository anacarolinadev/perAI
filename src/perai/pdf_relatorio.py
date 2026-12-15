"""Gerador de PDF do relatorio (sem dependencias externas).

Converte o Markdown do relatorio em um PDF A4 simples, com Helvetica e
WinAnsiEncoding, suficiente para leitura e impressao do documento final.
"""

from __future__ import annotations

import re
import unicodedata

LARGURA = 595
ALTURA = 842
MARGEM = 54
LARGURA_UTIL = LARGURA - 2 * MARGEM


def _limpar_inline(texto: str) -> str:
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    texto = texto.replace("**", "").replace("__", "").replace("`", "")
    texto = re.sub(r"(?<!\w)\*(?!\s)([^*]+)\*", r"\1", texto)
    return texto


def _blocos(markdown: str) -> list[dict]:
    blocos: list[dict] = []
    for linha in markdown.splitlines():
        texto = linha.rstrip()
        if not texto.strip():
            blocos.append({"texto": "", "tamanho": 10, "negrito": False, "espaco": 6, "recuo": 0})
            continue
        if texto.strip() in ("---", "***"):
            continue
        if texto.startswith("|"):
            celulas = [c.strip() for c in texto.strip().strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in celulas):
                continue
            blocos.append(
                {
                    "texto": " | ".join(celulas),
                    "tamanho": 8.6,
                    "negrito": False,
                    "espaco": 1,
                    "recuo": 0,
                }
            )
            continue
        if texto.startswith("#"):
            nivel = len(texto) - len(texto.lstrip("#"))
            conteudo = _limpar_inline(texto.lstrip("#").strip())
            if nivel <= 1:
                blocos.append({"texto": conteudo, "tamanho": 16, "negrito": True, "espaco": 6, "recuo": 0})
            elif nivel == 2:
                blocos.append({"texto": conteudo, "tamanho": 12.5, "negrito": True, "espaco": 10, "recuo": 0})
            else:
                blocos.append({"texto": conteudo, "tamanho": 11, "negrito": True, "espaco": 8, "recuo": 0})
            continue
        if texto.startswith(">"):
            blocos.append(
                {
                    "texto": _limpar_inline(texto.lstrip("> ").strip()),
                    "tamanho": 9.4,
                    "negrito": False,
                    "espaco": 3,
                    "recuo": 10,
                }
            )
            continue
        if texto.startswith(("- ", "* ")):
            blocos.append(
                {
                    "texto": "- " + _limpar_inline(texto[2:].strip()),
                    "tamanho": 10,
                    "negrito": False,
                    "espaco": 1,
                    "recuo": 8,
                }
            )
            continue
        blocos.append(
            {
                "texto": _limpar_inline(texto.strip()),
                "tamanho": 10,
                "negrito": False,
                "espaco": 2,
                "recuo": 0,
            }
        )
    return blocos


def _quebrar(texto: str, tamanho: float, largura: float) -> list[str]:
    if not texto:
        return [""]
    maximo = max(24, int(largura / (tamanho * 0.5)))
    palavras = texto.split()
    linhas: list[str] = []
    atual = ""
    for palavra in palavras:
        candidata = f"{atual} {palavra}".strip()
        if len(candidata) <= maximo:
            atual = candidata
        else:
            if atual:
                linhas.append(atual)
            while len(palavra) > maximo:
                linhas.append(palavra[:maximo])
                palavra = palavra[maximo:]
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas or [""]


def _texto_pdf(texto: str) -> bytes:
    texto = unicodedata.normalize("NFC", texto)
    dados = texto.encode("cp1252", "replace")
    dados = dados.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    return b"(" + dados + b")"


def _paginas(blocos: list[dict]) -> list[bytes]:
    paginas: list[bytes] = []
    conteudo = bytearray()
    y = ALTURA - MARGEM

    def desenhar(texto: str, tamanho: float, negrito: bool, x: float) -> None:
        nonlocal y
        fonte = b"/F2" if negrito else b"/F1"
        comando = (
            b"BT "
            + fonte
            + f" {tamanho:.1f} Tf 1 0 0 1 {x:.1f} {y:.1f} Tm ".encode("ascii")
            + _texto_pdf(texto)
            + b" Tj ET\n"
        )
        conteudo.extend(comando)

    for bloco in blocos:
        y -= bloco["espaco"]
        tamanho = bloco["tamanho"]
        if bloco["texto"]:
            for linha in _quebrar(bloco["texto"], tamanho, LARGURA_UTIL - bloco["recuo"]):
                if y < MARGEM + tamanho:
                    paginas.append(bytes(conteudo))
                    conteudo = bytearray()
                    y = ALTURA - MARGEM
                desenhar(linha, tamanho, bloco["negrito"], MARGEM + bloco["recuo"])
                y -= tamanho * 1.35
        else:
            y -= 3
    if conteudo:
        paginas.append(bytes(conteudo))
    return paginas or [b""]


def gerar_pdf_relatorio(markdown: str) -> bytes:
    """Monta um PDF A4 com o conteudo do relatorio."""
    paginas = _paginas(_blocos(markdown))
    total = len(paginas)

    conteudos = [b"<< /Length %d >>\nstream\n" % len(p) + p + b"\nendstream" for p in paginas]
    pagina_nums = [6 + 2 * i for i in range(total)]
    kids = " ".join(f"{n} 0 R" for n in pagina_nums)

    objetos: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {total} >>".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    for i, conteudo in enumerate(conteudos):
        numero_conteudo = 5 + 2 * i
        numero_pagina = 6 + 2 * i
        objetos.append(conteudo)
        objetos.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {LARGURA} {ALTURA}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {numero_conteudo} 0 R >>"
            ).encode("ascii")
        )

    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for indice, objeto in enumerate(objetos, start=1):
        offsets.append(len(saida))
        saida += f"{indice} 0 obj\n".encode("ascii") + objeto + b"\nendobj\n"

    inicio_xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n".encode("ascii")
    saida += b"0000000000 65535 f \n"
    for offset in offsets:
        saida += f"{offset:010d} 00000 n \n".encode("ascii")
    saida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n"
    ).encode("ascii")
    return bytes(saida)
