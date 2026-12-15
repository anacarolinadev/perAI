"""Relatorio parcial: cruzamento entre relatos e escores dos instrumentos."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from . import config
from .llm import RespostaLLM

MAPA_DIMENSOES = {
    "exaustao": {
        "rotulo": "Exaustao",
        "bat": ["exaustao"],
        "cbi": ["burnout_pessoal", "burnout_trabalho"],
    },
    "distanciamento": {"rotulo": "Distanciamento mental", "bat": ["distanciamento_mental"], "cbi": []},
    "cognitivo": {"rotulo": "Declinio cognitivo", "bat": ["declinio_cognitivo"], "cbi": []},
    "emocional": {"rotulo": "Declinio emocional", "bat": ["declinio_emocional"], "cbi": []},
}

ELEVADO = {"elevado", "muito elevado"}


def nome_arquivo(caso_id: str, formato: str) -> str:
    """Nome estavel e seguro para o download do relatorio."""
    formato = formato.lower()
    if formato not in ("md", "json", "pdf"):
        raise ValueError("Formato de download deve ser 'md', 'json' ou 'pdf'.")
    seguro = re.sub(r"[^A-Za-z0-9_-]", "", caso_id or "caso")[:60]
    data = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d")
    return f"perai-relatorio-{seguro}-{data}.{formato}"


def _fmt_prob(valor: float) -> str:
    return f"{valor * 100:.0f}%"


def _tabela_testes(testes: list[dict]) -> str:
    if not testes:
        return "_Nenhum teste aplicado ate o momento._\n"
    linhas = [
        "| Instrumento | Escala | Itens | Media | Faixa descritiva |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for teste in testes:
        resultado = teste["resultado"]
        for chave, escala in resultado.get("escalas", {}).items():
            linhas.append(
                f"| {resultado['nome']} ({resultado['versao']}) | {escala.get('rotulo', chave)} | "
                f"{escala.get('n_itens', '-')} | {escala.get('media', '-')} | {escala.get('faixa', '-')} |"
            )
        if resultado.get("total_media") is not None:
            linhas.append(
                f"| {resultado['nome']} | Total (23 itens) | 23 | {resultado['total_media']} | "
                f"{resultado.get('total_faixa', '-')} |"
            )
    return "\n".join(linhas) + "\n"


def _cruzamento(caso: dict) -> list[dict]:
    triagem = caso.get("triagem") or {}
    testes = caso.get("testes") or []
    por_relato = triagem.get("por_relato") or []
    linhas = []
    for dimensao, mapa in MAPA_DIMENSOES.items():
        relatos_com_sinal = [
            r["relato"] for r in por_relato if r.get("sinais", {}).get(dimensao)
        ]
        evidencias = []
        for r in por_relato:
            termos = r.get("sinais", {}).get(dimensao, [])
            if termos:
                evidencias.append({"relato": r["relato"], "termos": termos, "tokens_modelo": r.get("explicacao", [])[:3]})
        escores = []
        for teste in testes:
            resultado = teste["resultado"]
            for chave in mapa["bat"] + mapa["cbi"]:
                escala = resultado.get("escalas", {}).get(chave)
                if escala and escala.get("media") is not None:
                    escores.append(
                        {
                            "instrumento": resultado["nome"],
                            "escala": escala["rotulo"],
                            "media": escala["media"],
                            "faixa": escala.get("faixa"),
                        }
                    )
        if not evidencias and not escores:
            continue
        elevado_relato = bool(relatos_com_sinal)
        elevado_teste = any(e.get("faixa") in ELEVADO for e in escores)
        if not escores:
            convergencia = "relato aguardando teste"
        elif elevado_relato and elevado_teste:
            convergencia = "convergente"
        elif elevado_relato and not elevado_teste:
            convergencia = "relato sem confirmacao no escore"
        elif elevado_teste and not elevado_relato:
            convergencia = "escore elevado sem correspondencia no relato"
        else:
            convergencia = "sem sinal relevante"
        linhas.append(
            {
                "dimensao": mapa["rotulo"],
                "evidencias": evidencias,
                "escores": escores,
                "convergencia": convergencia,
            }
        )
    return linhas


def _secao_cruzamento(cruzamento: list[dict]) -> str:
    if not cruzamento:
        return "_Nao aplicavel: nenhum teste respondido para este caso._\n"
    blocos = []
    for linha in cruzamento:
        texto = [f"**{linha['dimensao']}** - {linha['convergencia']}."]
        if linha["evidencias"]:
            trechos = "; ".join(
                f"{e['relato']}: {', '.join(e['termos'][:4])}" for e in linha["evidencias"]
            )
            texto.append(f"- Relatos: {trechos}.")
        if linha["escores"]:
            escores = "; ".join(
                f"{e['instrumento']} / {e['escala']} = {e['media']} ({e['faixa']})" for e in linha["escores"]
            )
            texto.append(f"- Testes: {escores}.")
        blocos.append("\n".join(texto))
    return "\n\n".join(blocos) + "\n"


def _narrativa(caso: dict, resposta_llm: RespostaLLM | None) -> str:
    triagem = caso.get("triagem") or {}
    if resposta_llm and resposta_llm.origem == "llm" and resposta_llm.texto:
        return resposta_llm.texto
    decisao = triagem.get("decisao")
    if decisao == "prosseguir_testes":
        return (
            "Os relatos analisados apresentam sinais compativeis com a suspeita de burnout "
            "em contexto ocupacional (exaustao e/ou distanciamento mental), motivo pelo qual "
            "foi sugerida a aplicacao dos instrumentos indicados. Os escores devem ser lidos "
            "como apoio descritivo, nunca como confirmacao diagnostica."
        )
    if decisao == "risco_agudo":
        return (
            "Foi identificado sinal de risco suicida que exige prioridade absoluta sobre a "
            "investigacao de burnout. O fluxo de testes foi interrompido e o protocolo de "
            "seguranca deve ser acionado imediatamente por profissional habilitado."
        )
    return (
        "Os relatos nao atendem, no momento, aos criterios de suspeita de burnout do CID-11 "
        "(contexto ocupacional e padrao de exaustao/distanciamento). Foram levantadas "
        "hipoteses alternativas que devem ser investigadas antes de qualquer instrumento "
        "especifico de burnout."
    )


def montar_relatorio(caso: dict, resposta_llm: RespostaLLM | None = None) -> dict:
    triagem = caso.get("triagem") or {}
    testes = caso.get("testes") or []
    cruzamento = _cruzamento(caso)
    agora = datetime.now(timezone.utc).astimezone().strftime("%d/%m/%Y %H:%M")
    modelo_versao = caso.get("modelo_versao", "desconhecida")
    titulo = "Relatorio final" if testes else "Relatorio parcial"

    linhas_alertas = "\n".join(f"- {a}" for a in triagem.get("alertas", [])) or "- Nenhum alerta adicional."
    linhas_diferenciais = "\n".join(
        f"- **{d['condicao']}** - {d['n']} relato(s) semelhante(s) na base; "
        f"exemplo: {d['exemplos'][0]['justificativa']}"
        for d in triagem.get("diferenciais_considerados", [])
    ) or "- Nenhuma condicao alternativa destacada."

    encaminhamentos = []
    if triagem.get("encaminhamento_psiquiatrico"):
        encaminhamentos.append(triagem["encaminhamento_psiquiatrico"])
    por_risco = triagem.get("risco", {}).get("por_relato", [])
    if por_risco:
        pior = max(
            por_risco,
            key=lambda r: {"nenhum": 0, "baixo": 1, "moderado": 2, "alto": 3}.get(r["nivel"], 0),
        )
        if pior["nivel"] != "nenhum":
            encaminhamentos.append(pior["encaminhamento"])
    if triagem.get("decisao") == "prosseguir_testes":
        encaminhamentos.append(
            "Discutir os escores com o paciente, articular intervencoes no trabalho "
            "(redistribuicao de carga, apoio da lideranca, pausas) e reavaliar em 4-8 semanas."
        )
    if triagem.get("decisao") == "investigar_outras_condicoes":
        encaminhamentos.append(
            "Solicitar avaliacao clinica/psicologica para investigar as hipoteses alternativas "
            "e descartar causas medicas (ex.: hipotireoidismo, apneia, anemia, uso de substancias)."
        )
    if not encaminhamentos:
        encaminhamentos.append("Manter acompanhamento psicologico e reavaliar conforme evolucao.")

    markdown = f"""# {titulo} - perAI

**Caso:** `{caso.get('id')}` | **Gerado em:** {agora} | **Versao do modelo:** `{modelo_versao}`

> {config.AVISO_LEGAL}

## 1. Dados do atendimento

- Codigo do paciente: **{caso.get('codigo_paciente', '-')}**
- Codigo do Psicologo(a): **{caso.get('codigo_psicologo', '-')}**
- Relatos recebidos: **{len(caso.get('relatos', []))}**
- Consentimento registrado: **{'sim' if caso.get('consentimento') else 'nao'}**
- Dados pessoais: **nao coletados** (sem nome, CPF, CNPJ, cartao, telefone, e-mail, @ ou URL)

## 2. Sintese

- Suspeita de burnout: **{'sim' if triagem.get('suspeita_burnout') else 'nao'}**
- Confianca agregada: **{_fmt_prob(triagem.get('confianca', 0))}**
- Vinculo com trabalho descrito: **{'sim' if triagem.get('vinculo_trabalho') else 'nao'}**
- Decisao do fluxo: **{triagem.get('decisao')}**
- Proximo passo: {triagem.get('proximo_passo')}

Probabilidades agregadas: sim **{_fmt_prob(triagem.get('probabilidades_agregadas', {}).get('sim', 0))}**,
nao **{_fmt_prob(triagem.get('probabilidades_agregadas', {}).get('nao', 0))}**,
ambiguo **{_fmt_prob(triagem.get('probabilidades_agregadas', {}).get('ambiguo', 0))}**.

{_narrativa(caso, resposta_llm)}

## 3. Achados por relato

{_achados_por_relato(caso)}

## 4. Hipoteses alternativas consideradas

{linhas_diferenciais}

## 5. Testes psicologicos aplicados

{_tabela_testes(testes)}
{_nota_testes(testes)}

## 6. Cruzamento relatos x testes

{_secao_cruzamento(cruzamento)}

## 7. Alertas

{linhas_alertas}

## 8. Encaminhamentos sugeridos

{chr(10).join(f'- {e}' for e in encaminhamentos)}

## 9. Limitacoes

- Ferramenta de apoio: nao fecha diagnostico e nao substitui entrevista clinica.
- BAT e CBI-Br nao possuem pontos de corte clinicos validados na versao brasileira; as faixas sao descritivas.
- A base de conhecimento e academica e limitada (relatos sinteticos); pode conter vieses de amostragem e de linguagem.
- Dados sensiveis: uso condicionado a consentimento e a base legal da LGPD (art. 11).
- CRP nao e coletado: o registro profissional e de uso exclusivo do psicologo no documento final validado por ele.

## 10. Fontes

{_fontes(caso)}

---

_Relatorio gerado automaticamente pelo perAI {config.VERSAO_API}. Revisao obrigatoria por psicologo(a) responsavel._
"""

    return {
        "markdown": markdown,
        "json": {
            "caso_id": caso.get("id"),
            "titulo": titulo,
            "gerado_em": agora,
            "modelo_versao": modelo_versao,
            "codigo_paciente": caso.get("codigo_paciente"),
            "codigo_psicologo": caso.get("codigo_psicologo"),
            "triagem": triagem,
            "testes": testes,
            "cruzamento": cruzamento,
            "alertas": triagem.get("alertas", []),
            "encaminhamentos": encaminhamentos,
            "limitacoes": [
                "apoio a decisao, nao diagnostico",
                "sem pontos de corte clinicos validados para BAT/CBI-Br",
                "base sintetica e limitada",
            ],
            "llm": resposta_llm.para_dict() if resposta_llm else None,
        },
    }


def _achados_por_relato(caso: dict) -> str:
    blocos = []
    for relato in caso.get("relatos", []):
        analise = next(
            (p for p in (caso.get("triagem") or {}).get("por_relato", []) if p["relato"] == relato["id"]),
            None,
        )
        if not analise:
            continue
        termos = ", ".join(f"`{t['token']}`" for t in analise.get("explicacao", [])[:5]) or "-"
        sinais = "; ".join(f"{k}: {', '.join(v[:4])}" for k, v in analise.get("sinais", {}).items() if v) or "nenhum"
        blocos.append(
            f"### {relato['id']}\n\n"
            f"- Classificacao do modelo: **{analise['rotulo']}** "
            f"({_fmt_prob(analise['probabilidades'].get(analise['rotulo'], 0))})\n"
            f"- Vinculo ocupacional: {'sim' if analise['vinculo_trabalho'] else 'nao'}\n"
            f"- Sinais lexicais: {sinais}\n"
            f"- Tokens de maior peso (explicacao): {termos}\n"
            f"- Trecho analisado: \"{relato['texto'][:280]}{'...' if len(relato['texto']) > 280 else ''}\"\n"
        )
    return "\n".join(blocos) or "_Sem relatos._"


def _fontes(caso: dict) -> str:
    fontes = (caso.get("triagem") or {}).get("fontes", [])
    linhas = [f"- {f['fonte']}" for f in fontes]
    linhas.append("- CFP. Inteligencia Artificial na Psicologia: guia para uma pratica etica e responsavel (2025).")
    linhas.append("- CFP. Orientacoes sobre testes psicologicos online; Resolucao sobre TICs.")
    return "\n".join(linhas)


def _nota_testes(testes: list[dict]) -> str:
    if not testes:
        return ""
    cautelas = []
    for teste in testes:
        resultado = teste["resultado"]
        if resultado.get("cautela") and resultado["cautela"] not in cautelas:
            cautelas.append(resultado["cautela"])
    return "\n".join(f"> **Cautela:** {c}" for c in cautelas)
