"""Normalizacao, deteccao de identificadores e vetorizacao por hashing."""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter
from typing import Iterable

import numpy as np

TOKEN_RE = re.compile(r"[a-z0-9]+")

CPF_RE = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
CNPJ_RE = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
CARTAO_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
TELEFONE_RE = re.compile(r"\b(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[-\s]?\d{4}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
REDE_SOCIAL_RE = re.compile(r"(?<!\w)@[\w.]{2,}")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
CRP_RE = re.compile(r"\bCRP\b|\b\d{2}/\d{5,6}\b", re.IGNORECASE)


def normalizar(texto: str) -> str:
    texto = (texto or "").lower()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()


def tokens(texto: str) -> list[str]:
    return TOKEN_RE.findall(normalizar(texto))


def ngramas(texto: str) -> list[str]:
    """Unigramas + bigramas de palavras (mantem ordem para explicabilidade)."""
    tk = tokens(texto)
    grams = list(tk)
    grams.extend(f"{a}_{b}" for a, b in zip(tk, tk[1:]))
    return grams


def _hash_idx(gram: str, dim: int) -> int:
    return int.from_bytes(hashlib.md5(gram.encode("utf-8")).digest()[:8], "big") % dim


IDENTIFICADORES = {
    "CPF": CPF_RE,
    "CNPJ": CNPJ_RE,
    "cartao": CARTAO_RE,
    "telefone": TELEFONE_RE,
    "e-mail": EMAIL_RE,
    "rede social (@)": REDE_SOCIAL_RE,
    "URL": URL_RE,
    "CRP": CRP_RE,
}


def detectar_identificadores(texto: str) -> list[str]:
    """Lista os tipos de identificador direto presentes no texto.

    O sistema nao coleta nem mascara esses dados: ele recusa a entrada para
    que nada seja transmitido, processado ou armazenado.
    """
    return sorted({nome for nome, regex in IDENTIFICADORES.items() if regex.search(texto or "")})


class VetorizadorHashing:
    """Vetorizador leve (hashing + IDF), sem dependencia de vocabulario fixo.

    O IDF e ajustado no treino e guardado junto ao modelo, reproduzindo
    exatamente a mesma transformacao na inferencia.
    """

    def __init__(self, dim: int = 2048) -> None:
        self.dim = dim
        self.idf = np.ones(dim, dtype=np.float64)

    def _contar(self, texto: str) -> tuple[list[int], list[float]]:
        contagem = Counter(_hash_idx(g, self.dim) for g in ngramas(texto))
        if not contagem:
            return [], []
        total = sum(contagem.values())
        idx = list(contagem.keys())
        valores = [math.log1p(contagem[i]) * self.idf[i] for i in idx]
        norma = math.sqrt(sum(v * v for v in valores)) or 1.0
        return idx, [v / norma for v in valores]

    def transformar(self, textos: Iterable[str]) -> np.ndarray:
        textos = list(textos)
        saida = np.zeros((len(textos), self.dim))
        for lin, texto in enumerate(textos):
            idx, vals = self._contar(texto)
            if idx:
                saida[lin, idx] = vals
        return saida

    def transformar_um(self, texto: str) -> np.ndarray:
        vetor = np.zeros(self.dim, dtype=np.float64)
        idx, vals = self._contar(texto)
        if idx:
            vetor[idx] = vals
        return vetor

    def ajustar_idf(self, corpus: Iterable[str], rotulos: Iterable[str] | None = None) -> None:
        corpus = list(corpus)
        n_docs = max(len(corpus), 1)
        df = np.zeros(self.dim, dtype=np.float64)
        for texto in corpus:
            for i in set(_hash_idx(g, self.dim) for g in ngramas(texto)):
                df[i] += 1
        self.idf = np.log((1 + n_docs) / (1 + df)) + 1.0
