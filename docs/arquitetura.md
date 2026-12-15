# Arquitetura do perAI

Documento de arquitetura do MVP entregue nas semanas 7-8. Descreve visao de componentes,
fluxo dos agentes, contratos de API, modelo de dados e decisoes tecnicas (ADRs).

## 1. Objetivos e restricoes

**Objetivo funcional.** Receber 1-3 relatos do mesmo paciente, decidir se o quadro e
compativel com suspeita de burnout (CID-11 QD85), indicar/apurar testes psicologicos,
sinalizar risco suicida e dependencia, e emitir relatorio parcial cruzando relatos e escores.

**Restricoes.**

- Apoio a decisao: nunca diagnostico autonomo.
- Dados sensiveis (LGPD art. 11): consentimento, minimizacao e recusa de identificadores.
- Operacao local e de baixo custo (sem dependencia obrigatoria de nuvem/LLM).
- Explicabilidade: cada decisao precisa de fonte/evidencia auditavel.
- Equipe pequena, prazo curto: stack Python com NumPy + FastAPI, sem servicos gerenciados.

## 2. Visao de componentes

```mermaid
flowchart LR
  subgraph Cliente
    UI[App web / docs]
    AUT[entrar / cadastrar]
    CLI[CLI perai]
  end

  subgraph API["Camada HTTP (FastAPI)"]
    ROTAS[Rotas /v1]
    VAL[Validacao Pydantic]
    AUTH[Auth: registrar/login/logout]
    PUB[Rotas publicas /v1/publico]
  end

  subgraph Nucleo
    ORQ[Orquestrador]
    A1[AgenteTriagem]
    A2[AgenteAvaliacao]
    A3[AgenteRelatorio]
    CONV[Convite do paciente]
    TRI[Motor de triagem hibrida]
    RIS[Avaliador de risco/dependencia]
    INS[Instrumentos BAT/CBI]
    REP[Gerador de relatorio]
  end

  subgraph Conhecimento
    KB[(kb.json)]
    IDX[Indice TF-IDF]
    MOD[(modelo MLP)]
  end

  subgraph Infra
    ST[(Casos JSON + auditoria)]
    CRED[(psicologos.json: hash + salt)]
    SES[(sessoes em memoria)]
    PDFR[Gerador de PDF do relatorio]
    MON[Metricas em memoria]
    LLM[LLM opcional Ollama/OpenAI]
  end

  UI --> ROTAS
  AUT --> AUTH
  AUTH --> CRED
  AUTH --> SES
  ROTAS --> SES
  PUB --> CONV
  ROTAS --> PDFR
  CLI --> ORQ
  ROTAS --> VAL --> ORQ
  ORQ --> A1 --> TRI
  ORQ --> CONV
  TRI --> MOD
  TRI --> IDX
  TRI --> RIS
  A1 --> KB
  ORQ --> A2 --> INS
  ORQ --> A3 --> REP
  REP --> LLM
  ORQ --> ST
  API --> MON
```

## 3. Fluxo dos agentes

```mermaid
sequenceDiagram
  participant P as Psicologo(a)
  participant API
  participant O as Orquestrador
  participant T as AgenteTriagem
  participant M as Classificador (MLP)
  participant K as Base de conhecimento
  participant A as AgenteAvaliacao
  participant R as AgenteRelatorio
  participant PAC as Paciente

  P->>API: POST /v1/auth/registrar ou /v1/auth/login (codigo + senha)
  API-->>P: cookie de sessao HttpOnly
  P->>API: POST /v1/casos (1-3 relatos em texto e/ou PDF)
  API->>API: extrai texto do PDF em memoria e descarta o arquivo
  API->>O: abrir_caso
  O->>O: validar codigos + recusar identificadores + hash
  O->>T: executar(relatos)
  T->>M: prever + explicar (oclusao de tokens)
  T->>K: relatos/diferenciais/risco semelhantes
  T-->>O: analises + consolidacao (decisao)
  alt suspeita + vinculo ocupacional
    O-->>P: prosseguir_testes + instrumentos + link /teste/<token>
    P->>PAC: envia o link (validade 7 dias, uso unico)
    PAC->>API: GET /v1/publico/testes/{token}
    API-->>PAC: itens dos instrumentos
    PAC->>API: POST respostas
    API->>O: registrar_respostas(token)
    O->>A: apurar BAT/CBI-Br
    A-->>O: escores + faixas
    P->>API: GET /relatorio
    API->>R: cruzar relatos x testes
    R->>R: LLM (opcional) ou template
    R-->>P: relatorio final (Markdown + JSON)
  else sem vinculo / hipotese alternativa
    O-->>P: investigar_outras_condicoes + diferenciais
  else risco alto
    O-->>P: risco_agudo + protocolo
  end
```

### Contratos dos agentes

| Agente | Entrada | Saida | Ferramentas |
| --- | --- | --- | --- |
| `AgenteTriagem` | relatos validados (sem identificadores) + codigos | analises por relato + decisao consolidada | classificador, base de conhecimento, avaliador de risco, avaliador de dependencia |
| `AgenteAvaliacao` | caso + respostas | escores por subescala e faixas | banco de itens, apuracao, alertas |
| `AgenteRelatorio` | caso completo | Markdown + JSON | cruzamento relato-teste, LLM, templates |

Cada agente grava `trace` com acao, detalhes e duracao. A trilha fica no caso e no
`/v1/casos/{id}`, permitindo reconstruir a decisao.

### Regra de decisao (triagem hibrida)

```
score = 0.40 * p_sim(modelo)
      + 0.25 * proporcao_de_vizinhos_rotulados_sim
      + 0.35 * cobertura_de_criterios (exaustao, distanciamento, ineficacia, vinculo)

suspeita  = vinculo_ocupacional E score >= 0.45
decisao   = risco_agudo            se risco == alto
          | prosseguir_testes      se suspeita
          | investigar_outras_condicoes  caso contrario
```

O vinculo ocupacional funciona como condicao de bloqueio porque o CID-11 restringe burnout
ao contexto de trabalho.

## 4. Modelo de dados

```mermaid
erDiagram
  CASO ||--o{ RELATO : contem
  CASO ||--|| TRIAGEM : gera
  CASO ||--o{ TESTE : aplica
  CASO ||--o| RELATORIO : emite
  CASO ||--o{ TRACE : audita
  TRIAGEM ||--o{ ANALISE : detalha
  TESTE ||--o{ ESCORE : produz
```

Arquivo do caso (`data/casos/caso-*.json`, conteudo pseudonimizado):

```json
{
  "id": "caso-...",
  "etapa": "aguardando_testes | testes_aplicados | relatorio_emitido | concluido_sem_testes",
  "consentimento": true,
  "codigo_paciente": "PAC-0001",
  "codigo_psicologo": "PSI-0001",
  "relatos": [{"id": "relato-1", "texto": "...", "hash": "..."}],
  "triagem": {"decisao": "...", "score_composto": 0.9, "por_relato": []},
  "convite": {
    "token": "<url-safe>",
    "criado_em": "...",
    "expira_em": "...",
    "usado_em": null
  },
  "respostas_paciente_em": null,
  "testes": [{"instrumento": "bat", "resultado": {"escalas": {}}}],
  "relatorio": {"markdown": "...", "json": {}},
  "trace": [{"agente": "AgenteTriagem", "acao": "consolidacao", "duracao_ms": 22.8}]
}
```

Auditoria: `data/casos/auditoria.jsonl` (uma linha por evento, com timestamp).

Credenciais do psicologo (`data/psicologos.json`, sem conteudo clinico):

```json
{
  "psicologos": {
    "PSI-0001": {
      "salt": "<hex>",
      "hash": "<PBKDF2-HMAC-SHA256>",
      "iteracoes": 260000,
      "criado_em": "2026-12-13T19:00:00+00:00"
    }
  }
}
```

As sessoes ficam em memoria (`SESSOES`) e expiram em 8 horas; reiniciar o servidor forca novo
login. O caso e vinculado ao `codigo_psicologo` da sessao; rotas de caso filtram por esse
codigo (isolamento entre profissionais).

## 5. Decisoes de arquitetura (ADRs)

**ADR-1 - Triagem hibrida em vez de classificador puro.**
Os datasets sao sinteticos e template-driven (82% de sobreposicao de n-gramas entre treino e
teste). Um classificador puro atinge 100% no teste e 41,6% em corpus externo. A combinacao
com regras e recuperacao de casos reduz a dependencia do modelo e mantem explicabilidade.
*Consequencia:* mais pesos para calibrar; necessidade de revisao clinica dos limiares.

**ADR-2 - Rede neural propria em NumPy.**
Requisito academico de construir e testar uma rede neural simples, com transparencia total de
arquitetura/treino e sem dependencia de GPU. *Consequencia:* menos recursos que frameworks
(treino em segundos, dataset pequeno).

**ADR-3 - LLM opcional com fallback deterministico.**
O LLM so redige a narrativa; nao decide classes, risco ou escores. Sem Ollama/OpenAI, o
sistema usa templates e continua funcional e reproduzivel. *Consequencia:* qualidade
narrativa varia, mas o comportamento clinico e estavel.

**ADR-4 - Sem retencao por padrao; disco como opt-in.**
O armazenamento padrao e em memoria (`ArmazenamentoMemoria`): o caso existe apenas durante o
processo e e descartado no reinicio, reduzindo o risco de dado sensivel em repouso. A
gravacao em JSON (`Armazenamento`, via `PERAI_PERSISTIR=1`) fica disponivel para demonstracao
e auditoria local. *Consequencia:* no modo padrao nao ha historico entre execucoes nem
escalabilidade multi-instancia; migracao para PostgreSQL + cifra e o proximo passo.

**ADR-5 - Base de conhecimento versionada em JSON + indice TF-IDF.**
Sem vetores densos/FAISS: menor custo, funciona offline e devolve fonte e termos. *Consequencia:*
recall semantico menor que embeddings; aceitavel para 4000 documentos.

**ADR-6 - Autenticacao local com codigo + senha.**
Cadastro e login proprios, sem dependencia externa: senha em PBKDF2-HMAC-SHA256 (260 mil
iteracoes, salt por usuario), comparacao em tempo constante, cookie `HttpOnly`/`SameSite=Lax`
e limite de tentativas. Sessoes em memoria (single-process). *Consequencia:* sem SSO, sem
recuperacao de senha e com necessidade de HTTPS em producao; migrar para identidade gerenciada
fica no backlog.

**ADR-7 - PDF lido em memoria e descartado.**
O psicologo pode anexar relatos em PDF (1-3 arquivos, ate 5 MB, 10 paginas). A API extrai o
texto em memoria com `pypdf`, aplica a mesma validacao de identificadores e descarta o
binario. *Consequencia:* PDFs escaneados (sem camada de texto) sao recusados; nenhum arquivo
fica em disco.

**ADR-8 - Link publico de testes com token unico.**
Com suspeita de burnout, o paciente responde pelo link `/teste/<token>` (validade de 7 dias,
uso unico), sem login. O relatorio final exige respostas registradas; antes disso a API
responde 409. *Consequencia:* o link e uma credencial de posse - deve ser enviado por canal
seguro e pode ser reemitido pelo psicologo.

**ADR-9 - Relatorio final em PDF gerado localmente.**
O endpoint `?formato=pdf` converte o Markdown em PDF A4 com um gerador proprio (Helvetica,
WinAnsi, paginacao), sem dependencia de servico externo. A interface oferece **Salvar como**
via File System Access API (escolha de pasta/nome, Chrome/Edge em contexto seguro) com
fallback para o download classico na pasta de downloads; a tela confirma o resultado.
*Consequencia:* layout simples (sem recursos avancados de tipografia) e sem marca
d'agua/assinatura digital.

## 6. Requisitos nao funcionais

| Requisito | Meta | Situacao no MVP |
| --- | --- | --- |
| Latencia de triagem | < 2 s por caso | ~20-60 ms por relato (medido em `/metrics`) |
| Custo de LLM | rastreavel por caso | tokens e custo estimados em `llm_custo_usd` |
| Reprodutibilidade | seed + hash de dataset + commit | `run.json` e `registry.json` |
| Disponibilidade | local, single-node | sem SLA; `health` e logs |
| Seguranca | sem retencao por padrao (memoria) | persistencia opt-in ainda sem cifra (backlog) |
| Autenticacao | senha com hash + sessao | PBKDF2 260k + cookie HttpOnly; sem 2FA |
| Anexos PDF | processar sem persistir | extracao em memoria, limite 5 MB / 10 paginas |
| Link do paciente | uso unico, expiravel | token aleatorio, 7 dias, 409 ate responder |
| Relatorio PDF | gerado localmente | `pdf_relatorio.py`, A4, paginacao automatica |

## 7. Escopo futuro

1. Re-treinar com relatos reais anonimizados e validar com psicologos (estudo de concordancia).
2. Banco relacional com criptografia e controle de acesso por papel.
3. Calibracao formal (Platt/isotonic) e deteccao de drift com dados de producao.
4. Integracao SATEPSI para checar modalidade de aplicacao do instrumento.
5. Aplicacao dos itens do ECB a partir do manual completo.
