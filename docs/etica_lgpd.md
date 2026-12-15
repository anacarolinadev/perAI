# Avaliacao etica, LGPD e vies - perAI

Este documento cobre a avaliacao etica exigida no entregavel (LGPD/vies), o mapeamento para
as normas do Conselho Federal de Psicologia e as mitigacoes implementadas no MVP.

## 1. Natureza do sistema e limites de autonomia

O perAI e um **instrumento de apoio a decisao**. Ele nao:

- fecha diagnostico de burnout ou de qualquer outro quadro;
- prescreve tratamento, medicacao ou afastamento;
- decide sozinho encaminhamentos de urgencia (apenas sinaliza e orienta o protocolo);
- substitui entrevista clinica, vinculo terapeutico ou julgamento profissional.

O CID-11 classifica burnout como fenomeno ocupacional (QD85), nao como doenca. O sistema
trata a suspeita como hipotese a ser investigada, com condicao de bloqueio: sem vinculo
ocupacional descrito, a decisao e investigar outras condicoes.

Base normativa:

- **Resolucao CFP no 9/2024** - exercicio mediado por TDICs; exige que testes tenham parecer
  favoravel no SATEPSI na modalidade aplicada, avaliacao de viabilidade das ferramentas e
  meios de atender urgencias.
- **CFP (2025) - Inteligencia Artificial na Psicologia**: IA como instrumento auxiliar,
  transparencia sobre uso, dever de informar riscos e criterios de funcionamento.
- **CFP (2026) - Nota publica** sobre modalidades de aplicacao de testes (SATEPSI).
- **Codigo de Etica Profissional do Psicologo** (CEPP): sigilo, competencia, nao-dano.

## 2. LGPD

### 2.1 Dados tratados

| Dado | Classificacao | Finalidade | Retencao sugerida |
| --- | --- | --- | --- |
| Relatos clinicos | sensivel (art. 5, II) | triagem e relatorio | apenas memoria (padrao) |
| Codigo do paciente / codigo do psicologo | pseudonimo | identificar o caso e o responsavel | apenas memoria (padrao) |
| Escores de instrumentos | sensivel | cruzamento relato-teste | apenas memoria (padrao) |
| Trilha de auditoria | pseudonimo | rastreabilidade | memoria (padrao) |
| Identificadores diretos (CPF, CNPJ, cartao, telefone, e-mail, @, URL) | sensivel | **nao coletados** | recusados na entrada, nunca gravados |
| Credenciais do psicologo (codigo + hash da senha) | pessoal | autenticacao e controle de acesso | `data/psicologos.json`, senha nunca em texto puro |
| PDF de relato | sensivel | extracao do texto para a triagem | **nao armazenado**; binario descartado apos a extracao |
| Link de testes do paciente (token) | pseudonimo | o paciente responder aos instrumentos | no caso, ate expirar (7 dias) ou ser usado |
| CRP (registro profissional) | pessoal | **nao coletado** | recusado na entrada; uso exclusivo do Psicologo(a) no documento final |

### 2.2 Bases legais

- **Consentimento** (art. 7, I e art. 11, I) para o tratamento dos dados sensiveis de saude,
  coletado de forma previa, especifica, informada e registrada - a API recusa casos sem
  consentimento (`ValueError` -> HTTP 400).
- **Tutela da saude** (art. 11, II, f) pode fundamentar o uso por profissional de saude em
  contexto assistencial, mas o MVP adota consentimento como regra para reduzir risco.
- **Obrigacao legal/regulatoria** para guarda de prontuario, quando aplicavel ao servico.
- **Execucao de contrato / legitimo interesse** (art. 7, V e IX) para autenticar o profissional
  e proteger o acesso aos casos; guardamos apenas codigo, salt, hash e data de criacao.

### 2.3 Principios aplicados

| Principio | Implementacao |
| --- | --- |
| Finalidade | o sistema so processa dados para triagem e relatorio; nao ha analytics de marketing |
| Minimizacao | identificacao apenas por codigos; 1-3 relatos sem identificadores; LLM recebe apenas a sintese (nao o relato integral) |
| Transparencia | aviso legal na API e na UI, `/docs`, relatorio com fontes e probabilidades |
| Seguranca | recusa de identificadores na entrada e **modo sem retencao como padrao**; persistencia em disco e opt-in e ainda sem cifra (backlog) |
| Prestacao de contas | trilha `trace` por agente + auditoria JSONL + registro de versao do modelo |
| Nao discriminacao | sem uso de genero/raca/idade nas decisoes; vieses monitorados (secao 4) |
| Controle de acesso | login por codigo + senha; cada psicologo so acessa os proprios casos (404 para os demais) |

### 2.4 Direitos dos titulares

No modo padrao (sem retencao) o direito a exclusao e atendido por desenho: o caso nao e
gravado e desaparece no reinicio do processo. No modo com persistencia, o acesso e a
exclusao usam o identificador do caso e `Armazenamento.remover()` sobre
`data/casos/caso-*.json`, registrando o evento na auditoria sem apagar o registro de que
houve tratamento (para fins de conformidade).

### 2.5 Fluxo de dados

```mermaid
flowchart LR
  A[Relato digitado e/ou PDF + codigos] --> P[PDF lido em memoria e descartado]
  P --> B[Validacao: recusa CPF, CNPJ, cartao, telefone, e-mail, @, URL]
  B --> C[Caso em memoria: codigos + relato clinico]
  C --> D[Triagem + testes]
  D --> E[Relatorio Markdown/JSON]
  C -.->|opt-in PERAI_PERSISTIR=1| F[Disco: data/casos + auditoria]
  D -.->|opcional e sintetico| L[LLM local/Ollama]
```

Por padrao, **nenhum conteudo clinico e gravado em disco**: `ArmazenamentoMemoria` mantem os
casos apenas no processo e os descarta no reinicio. A persistencia em `data/casos` exige
`PERAI_PERSISTIR=1` e deve ser tratada como tratamento de dado sensivel (base legal,
retencao e cifra). Nenhum dado sai da maquina por padrao: o LLM e opcional, recebe somente a
sintese numerica da triagem e pode ser desligado com `PERAI_LLM_PROVIDER=offline`.

Quando o relato ou um codigo contem identificador direto, a requisicao e **recusada**
(HTTP 400) com a lista de tipos encontrados e a orientacao de remover o dado. Nada e
transmitido, processado ou armazenado antes dessa validacao.

O **CRP nao e aceito em nenhum campo**. O perAI foi desenhado como ferramenta de apoio, nao
de emissao de laudos; vincular um registro profissional a uma resposta de IA violaria o
Codigo de Etica do CFP e a LGPD, alem de aumentar o risco de confianca cega na automacao.
O CRP e de uso exclusivo do Psicologo(a) no documento final, validado por ele.

Os PDFs sao lidos em memoria apenas para extrair o texto; o arquivo nao e gravado. Um PDF
escaneado (sem texto) e recusado. Depois da triagem, se houver suspeita, o paciente recebe um
link pessoal (`/teste/<token>`) com validade de 7 dias e uso unico para responder aos testes.

## 3. Avaliacao de impacto (DPIA-lite)

| Risco | Probabilidade | Impacto | Mitigacao no MVP |
| --- | --- | --- | --- |
| Vazamento de dado sensivel em disco | baixa (padrao) / media (opt-in) | alto | padrao sem gravacao; quando habilitado, retencao curta e cifra no backlog |
| Reidentificacao a partir do relato | baixa | alto | identificadores diretos sao recusados; orientacao para nao inserir nomes no texto |
| Diagnostico incorreto por confianca excessiva | media | alto | aviso legal, probabilidades, explicacoes, revisao humana obrigatoria, bloqueio sem vinculo ocupacional |
| Falso negativo em risco suicida | media | critico | regras explicitas + base de risco + protocolo imediato; alerta visivel e prioritario |
| Falso positivo de risco | alta | medio | alerta nao impede atendimento, apenas prioriza avaliacao; texto orienta conduta |
| Vies de linguagem/regiao | alta | medio | avaliacao de vies por comprimento/contexto; limite declarado; re-treino com dados reais |
| Uso do LLM para decisao | baixa | alto | LLM so redige narrativa; classes/risco/escores vem de modelo e regras |
| Uso de teste fora da modalidade SATEPSI | media | alto | sistema apenas exibe itens e apura; aplicacao e do profissional; nota no relatorio |
| Vazamento de credenciais do profissional | baixa | medio | senha com PBKDF2 + salt, limite de tentativas, sessao expiravel e cookie HttpOnly |
| PDF malicioso ou gigante | baixa | medio | limite de 5 MB/10 paginas, leitura em memoria e descarte, sem gravar arquivo |
| Link de testes compartilhado indevidamente | media | medio | token aleatorio, validade de 7 dias, uso unico e reemissao pelo psicologo |
| Resposta em nome de outra pessoa | media | medio | link pessoal enviado pelo profissional; caso identificado apenas pelo codigo do paciente |

## 4. Vies e explicabilidade

### 4.1 Vieses identificados

1. **Vies de template**: os datasets sao gerados com molduras de frase; 82% dos relatos de
   teste compartilham n-gramas de 8 palavras com o treino. O modelo aprende a moldura, nao o
   construto. Mitigacao: triagem hibrida, avaliacao externa, card com limites.
2. **Vies de contexto**: termos ocupacionais dominam a classe `sim`; a triagem exige vinculo
   ocupacional explicito, o que protege contra atribuir ao trabalho quadros de outra origem,
   mas pode subdetectar burnout em relatos que nao usam vocabulario de trabalho.
3. **Vies demografico nao auditavel**: os datasets nao possuem genero, raca, idade ou regiao.
   Nao e possivel afirmar equidade. Mitigacao: registrar a limitacao; um estudo futuro podera
   coletar dados demograficos com base legal propria e consentimento especifico.
4. **Vies de comprimento**: avaliado em `scripts/evaluate.py`; relatos muito curtos tendem a
   ter menos evidencias e cair em `ambiguo`.

### 4.2 Explicabilidade

- **Por relato**: rotulo, probabilidades, tokens de maior contribuicao (oclusao), termos
  lexicais e casos semelhantes com fonte e score.
- **Por decisao**: pesos do score composto (modelo, base, regras) expostos na API/UI.
- **Por teste**: escores por subescala, faixa descritiva e cautela metodologica.
- **Por relatorio**: fontes citadas, versao do modelo, data e aviso legal.

## 5. Governanca e operacao

- **Responsavel tecnico**: psicologo(a) com registro ativo, que revisa toda saida.
- **Revisao humana**: obrigatoria antes de qualquer uso clinico; nenhum relatorio e enviado
  automaticamente ao paciente.
- **Registro**: `trace` + auditoria + hash do caso; versao do modelo no relatorio.
- **Capacitacao**: roteiro de uso, limites e leitura dos escores (ver `docs/testes_usuarios.md`).
- **Incidentes**: em caso de vazamento, acionar o encarregado (DPO) e a ANPD conforme art. 48
  da LGPD; preservar logs e notificar titulares quando houver risco relevante.
- **Acesso**: senha minima de 8 caracteres, hash PBKDF2-SHA256 com 260 mil iteracoes e salt
  por usuario; sessoes em memoria com expiracao de 8 horas; sem recuperacao de senha no MVP.
- **Retencao**: padrao sem gravacao (memoria). Quando `PERAI_PERSISTIR=1`, adotar 30 dias
  para conteudo clinico, com expurgo manual documentado e cifra antes de uso real.

## 6. Checklist etico do entregavel

- [x] Consentimento obrigatorio e registrado
- [x] Recusa de identificadores diretos (CPF, CNPJ, cartao, telefone, e-mail, @, URL)
- [x] Identificacao apenas por codigo de paciente e codigo de psicologo
- [x] Nao-diagnostico explicito em API, UI e relatorio
- [x] Prioridade absoluta para risco suicida
- [x] Encaminhamento psiquiatrico imediato/prioritario em caso de risco suicida
- [x] Encaminhamento psiquiatrico em sinais de dependencia
- [x] Explicabilidade por relato/decisao/teste
- [x] Avaliacao de vies e de vazamento de dados
- [x] Rastreabilidade (auditoria e versao do modelo)
- [x] Modo sem retencao como padrao (casos apenas em memoria)
- [x] Autenticacao por codigo + senha (hash PBKDF2) e isolamento por psicologo
- [x] Relatos em PDF processados em memoria e descartados (sem armazenar o arquivo)
- [x] Link de testes do paciente com token unico, expiravel e sem login
- [x] Relatorio final somente apos o registro das respostas do paciente
- [x] CRP recusado na entrada (codigo, relato e PDF)
- [x] Relatorio final disponivel em PDF para download
- [x] Referencias as resolucoes do CFP (2024/2025/2026)
- [ ] Cifra em repouso e controle de acesso (backlog)
- [ ] Estudo de equidade com dados demograficos sob base legal propria (backlog)
