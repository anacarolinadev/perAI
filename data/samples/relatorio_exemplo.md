# Relatorio final - perAI

**Caso:** `caso-96777fa4db` | **Gerado em:** 13/12/2026 21:07 | **Versao do modelo:** `mlp-20261213-2138`

> Ferramenta de apoio a decisao: os resultados gerados por IA nao substituem sua analise criteriosa, julgamento clinico e responsabilidade etica na avaliacao do caso. Nao coleta CPF, CNPJ, cartao, telefone, e-mail, @ ou URL: a identificacao e feita apenas por codigos de paciente e de psicologo.

## 1. Dados do atendimento

- Codigo do paciente: **PAC-0001**
- Codigo do Psicologo(a): **PSI-0001**
- Relatos recebidos: **1**
- Consentimento registrado: **sim**
- Dados pessoais: **nao coletados** (sem nome, CPF, CNPJ, cartao, telefone, e-mail, @ ou URL)

## 2. Sintese da triagem

- Suspeita de burnout: **sim**
- Confianca agregada: **79%**
- Vinculo com trabalho descrito: **sim**
- Decisao do fluxo: **prosseguir_testes**
- Proximo passo: Seguir para a etapa de testes psicologicos (BAT e/ou CBI-Br) e gerar relatorio parcial cruzando relatos e escores.

Probabilidades agregadas: sim **79%**,
nao **13%**,
ambiguo **8%**.

Os relatos analisados apresentam sinais compativeis com a suspeita de burnout em contexto ocupacional (exaustao e/ou distanciamento mental), motivo pelo qual foi sugerida a aplicacao dos instrumentos indicados. Os escores devem ser lidos como apoio descritivo, nunca como confirmacao diagnostica.

## 3. Achados por relato

### relato-1

- Classificacao do modelo: **sim** (79%)
- Vinculo ocupacional: sim
- Sinais lexicais: exaustao: exausto; distanciamento: cinico, perdi o entusiasmo; trabalho: trabalho, chefe, metas
- Tokens de maior peso (explicacao): `impossiveis`, `chefe`, `metas`, `que`, `o`
- Trecho analisado: "Faz meses que chego ao trabalho exausto e cinico. Meu chefe cobra metas impossiveis e perdi o entusiasmo pelo que faco."


## 4. Hipoteses alternativas consideradas

- Nenhuma condicao alternativa destacada.

## 5. Testes psicologicos aplicados

| Instrumento | Escala | Itens | Media | Faixa descritiva |
| --- | --- | ---: | ---: | --- |
| Burnout Assessment Tool (BAT - versao brasileira para o trabalho) | Exaustao | 8 | 4.0 | muito elevado |
| Burnout Assessment Tool (BAT - versao brasileira para o trabalho) | Distanciamento mental | 5 | 4.0 | muito elevado |
| Burnout Assessment Tool (BAT - versao brasileira para o trabalho) | Declinio no controle cognitivo | 5 | 4.0 | muito elevado |
| Burnout Assessment Tool (BAT - versao brasileira para o trabalho) | Declinio no controle emocional | 5 | 4.0 | muito elevado |
| Burnout Assessment Tool | Total (23 itens) | 23 | 4.0 | muito elevado |

> **Cautela:** BAT nao possui pontos de corte clinicos validados; faixas sao descritivas (Schaufeli et al., 2020).

## 6. Cruzamento relatos x testes

**Exaustao** - convergente.
- Relatos: relato-1: exausto.
- Testes: Burnout Assessment Tool / Exaustao = 4.0 (muito elevado).

**Distanciamento mental** - convergente.
- Relatos: relato-1: cinico, perdi o entusiasmo.
- Testes: Burnout Assessment Tool / Distanciamento mental = 4.0 (muito elevado).

**Declinio cognitivo** - escore elevado sem correspondencia no relato.
- Testes: Burnout Assessment Tool / Declinio no controle cognitivo = 4.0 (muito elevado).

**Declinio emocional** - escore elevado sem correspondencia no relato.
- Testes: Burnout Assessment Tool / Declinio no controle emocional = 4.0 (muito elevado).


## 7. Alertas

- Nenhum alerta adicional.

## 8. Encaminhamentos sugeridos

- Discutir os escores com o paciente, articular intervencoes no trabalho (redistribuicao de carga, apoio da lideranca, pausas) e reavaliar em 4-8 semanas.

## 9. Limitacoes

- Ferramenta de apoio: nao fecha diagnostico e nao substitui entrevista clinica.
- BAT e CBI-Br nao possuem pontos de corte clinicos validados na versao brasileira; as faixas sao descritivas.
- A base de conhecimento e academica e limitada (relatos sinteticos); pode conter vieses de amostragem e de linguagem.
- Dados sensiveis: uso condicionado a consentimento e a base legal da LGPD (art. 11).
- CRP nao e coletado: o registro profissional e de uso exclusivo do psicologo no documento final validado por ele.

## 10. Fontes

- OMS - CID-11 (QD85, 2022/2024)
- dataset_cid11_burnout.csv
- dataset_confusao_diagnostica.csv
- dataset_risco_suicidio.csv
- CFP. Inteligencia Artificial na Psicologia: guia para uma pratica etica e responsavel (2025).
- CFP. Orientacoes sobre testes psicologicos online; Resolucao sobre TICs.

---

_Relatorio gerado automaticamente pelo perAI v1. Revisao obrigatoria por psicologo(a) responsavel._
