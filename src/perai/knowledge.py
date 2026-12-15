"""Base de conhecimento e busca lexical explicavel (TF-IDF + cosseno)."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Iterable

from . import config
from .texto import normalizar, tokens


class IndiceTexto:
    """Indice invertido com TF-IDF e similaridade de cosseno.

    Implementacao sem dependencias externas, adequada ao tamanho do acervo
    (milhares de relatos e trechos) e auditavel: cada resultado devolve o
    documento-fonte e os termos em comum com a consulta.
    """

    def __init__(self) -> None:
        self.docs: list[dict] = []
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)
        self.idf: dict[str, float] = {}
        self.normas: list[float] = []

    def _termos(self, texto: str) -> list[str]:
        return [t for t in tokens(texto) if t not in STOPWORDS and len(t) > 1]

    def construir(self, docs: Iterable[dict]) -> "IndiceTexto":
        self.docs = []
        self.postings = defaultdict(dict)
        self.idf = {}
        self.normas = []
        df: dict[str, int] = defaultdict(int)
        for doc in docs:
            indice = len(self.docs)
            self.docs.append(doc)
            contagem: dict[str, int] = defaultdict(int)
            for termo in self._termos(doc.get("texto", "")):
                contagem[termo] += 1
            for termo, freq in contagem.items():
                self.postings[termo][indice] = freq
                df[termo] += 1
        n = max(len(self.docs), 1)
        self.idf = {t: math.log((1 + n) / (1 + f)) + 1.0 for t, f in df.items()}
        for i, doc in enumerate(self.docs):
            pesos = self._pesos_doc(doc.get("texto", ""))
            self.normas.append(math.sqrt(sum(p * p for p in pesos.values())) or 1.0)
        return self

    def _pesos_doc(self, texto: str) -> dict[str, float]:
        contagem: dict[str, int] = defaultdict(int)
        for termo in self._termos(texto):
            contagem[termo] += 1
        return {t: (1 + math.log(f)) * self.idf.get(t, 0.0) for t, f in contagem.items()}

    def buscar(self, consulta: str, k: int = 5, filtro: dict | None = None) -> list[dict]:
        consulta_pesos = self._pesos_doc(consulta)
        if not consulta_pesos:
            return []
        norma_q = math.sqrt(sum(p * p for p in consulta_pesos.values())) or 1.0
        pontuacao: dict[int, float] = defaultdict(float)
        for termo, peso in consulta_pesos.items():
            for indice, freq in self.postings.get(termo, {}).items():
                doc = self.docs[indice]
                if filtro and any(doc.get(campo) != valor for campo, valor in filtro.items()):
                    continue
                pontuacao[indice] += peso * (1 + math.log(freq)) * self.idf.get(termo, 0.0)
        resultados = []
        for indice, valor in sorted(pontuacao.items(), key=lambda x: x[1], reverse=True)[:k]:
            doc = dict(self.docs[indice])
            doc["score"] = round(valor / (norma_q * self.normas[indice]), 4)
            doc["termos"] = [t for t in consulta_pesos if t in self.postings and indice in self.postings[t]][:6]
            resultados.append(doc)
        return resultados


STOPWORDS = set(
    """a o e de da do das dos em no na nos nas um uma uns umas que se por para com sem
    ao aos as os me te lhe nos vos lhes meu minha seu sua nosso nossa este esta esse essa
    isso isto aquilo eu tu ele ela nos eles elas voce voces ja nao sim mas ou como quando
    onde porque muito mais menos sobre entre ate depois antes durante sempre nunca tambem
    so bem mal ser estar ter fazer ir vir poder querer ficar dar ver mesmo ainda""".split()
)


def carregar_kb(caminho: Path | None = None) -> dict:
    caminho = caminho or config.KB_PATH
    if not caminho.exists():
        raise FileNotFoundError(
            f"Base de conhecimento ausente em {caminho}. Rode: python scripts/build_kb.py"
        )
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


class BaseConhecimento:
    """Acesso de alto nivel a KB: criterios, diferenciais, instrumentos e trechos."""

    def __init__(self, dados: dict) -> None:
        self.dados = dados
        self.indice_relatos = IndiceTexto().construir(
            [
                {
                    "id": f"cid11#{ex['id']}",
                    "texto": ex["texto"],
                    "rotulo": ex["rotulo"],
                    "fonte": "dataset_cid11_burnout.csv",
                    "tipo": "relato_rotulado",
                }
                for ex in dados.get("exemplos_cid11", [])
            ]
        )
        self.indice_diferenciais = IndiceTexto().construir(
            [
                {
                    "id": f"conf#{ex['id']}",
                    "texto": ex["relato"],
                    "condicao": ex["condicao"],
                    "possibilidade_burnout": ex["possibilidade_burnout"],
                    "justificativa": ex["justificativa"],
                    "fonte": "dataset_confusao_diagnostica.csv",
                    "tipo": "diferencial",
                }
                for ex in dados.get("diferenciais", [])
            ]
        )
        self.indice_risco = IndiceTexto().construir(
            [
                {
                    "id": f"risco#{ex['id']}",
                    "texto": ex["relato"],
                    "nivel": ex["nivel"],
                    "tipo_sinal": ex.get("tipo_sinal", ""),
                    "fonte": "dataset_risco_suicidio.csv",
                    "tipo": "risco",
                }
                for ex in dados.get("risco_exemplos", [])
            ]
        )
        self.indice_trechos = IndiceTexto().construir(dados.get("trechos", []))

    # --- consultas -----------------------------------------------------
    def relatos_semelhantes(self, texto: str, k: int = 5) -> list[dict]:
        return self.indice_relatos.buscar(texto, k=k)

    def diferenciais_semelhantes(self, texto: str, k: int = 5) -> list[dict]:
        return self.indice_diferenciais.buscar(texto, k=k)

    def risco_semelhante(self, texto: str, k: int = 5) -> list[dict]:
        return self.indice_risco.buscar(texto, k=k)

    def trechos_relevantes(self, consulta: str, k: int = 4) -> list[dict]:
        return self.indice_trechos.buscar(consulta, k=k)

    def criterios(self) -> dict:
        return self.dados.get("cid11", {})

    def instrumentos(self) -> dict:
        return self.dados.get("instrumentos", {})

    def dependencia(self) -> dict:
        return self.dados.get("dependencia", {})

    def trecho_por_id(self, trecho_id: str) -> dict | None:
        for trecho in self.dados.get("trechos", []):
            if trecho.get("id") == trecho_id:
                return trecho
        return None
