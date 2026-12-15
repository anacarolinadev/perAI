"""Regras de minimizacao: apenas codigos de paciente/psicologo e relato clinico.

O perAI nao coleta identificadores diretos. Se o relato contiver CPF, CNPJ,
cartao, telefone, e-mail, arroba de rede social ou URL, a entrada e recusada
antes de qualquer processamento ou gravacao (LGPD art. 5, II e art. 6, III).
"""

from __future__ import annotations

import re

from .texto import detectar_identificadores

LIMITE_RELATO = 4000
MINIMO_RELATO = 15
CODIGO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$")


def validar_codigo(campo: str, valor: str) -> str:
    """Valida o codigo pseudonimo (paciente ou psicologo).

    Aceita 3-32 caracteres alfanumericos, ponto, hifen ou sublinhado. O codigo
    nao pode conter identificadores diretos (ex.: CPF usado como codigo).
    """
    valor = (valor or "").strip()
    rotulo = campo.replace("_", " ")
    if not valor:
        raise ValueError(f"Informe o {rotulo}: apenas um codigo pseudonimo, sem dados pessoais.")
    achados = detectar_identificadores(valor)
    if achados:
        if "CRP" in achados:
            raise ValueError(
                f"{rotulo.capitalize()} nao pode conter CRP. O perAI e uma ferramenta de apoio "
                "e nao emite laudos: o registro profissional e de uso exclusivo do psicologo no "
                "documento final, validado por ele."
            )
        raise ValueError(
            f"{rotulo.capitalize()} parece conter {', '.join(achados)}; use apenas um codigo pseudonimo."
        )
    if not CODIGO_RE.match(valor):
        raise ValueError(
            f"{rotulo.capitalize()} invalido: use 3-32 caracteres (letras, numeros, ponto, hifen ou _), "
            "sem espacos nem dados pessoais."
        )
    return valor


def validar_relato(texto: str, indice: int) -> str:
    """Valida o relato, recusando identificadores diretos e excesso de tamanho."""
    texto = (texto or "").strip()
    if len(texto) < MINIMO_RELATO:
        raise ValueError(
            f"Relato {indice} muito curto: descreva o caso com pelo menos {MINIMO_RELATO} caracteres."
        )
    if len(texto) > LIMITE_RELATO:
        raise ValueError(
            f"Relato {indice} excede {LIMITE_RELATO} caracteres; envie apenas o necessario para a triagem."
        )
    achados = detectar_identificadores(texto)
    if achados:
        if "CRP" in achados:
            raise ValueError(
                f"Relato {indice} contem CRP. O sistema nao coleta registro profissional: "
                "remova o CRP e envie apenas o relato clinico."
            )
        raise ValueError(
            f"Relato {indice} contem identificadores ({', '.join(achados)}). "
            "O sistema nao coleta esses dados: remova-os e envie apenas o relato clinico."
        )
    return texto
