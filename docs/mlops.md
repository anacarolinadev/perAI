# MLOps do perAI

O projeto usa MLOps "de bolso": pipeline reproduzivel, versionamento de dados e modelo,
registro de execucoes, gates de avaliacao, deploy local e monitoramento de latencia/custo.
Nada depende de servico gerenciado, o que mantem o MVP auditavel e executavel offline.

## 1. Ciclo de vida

```mermaid
flowchart LR
  A[Dados brutos] -->|build_kb.py| B[KB + manifesto SHA-256]
  B --> C[train_model.py]
  C --> D[Artefato + metricas + run]
  D --> E{evaluate.py<br/>gate de qualidade}
  E -->|aprovado| F[registry.json / promocao]
  E -->|reprovado| C
  F --> G[Deploy local uvicorn]
  G --> H[/metrics e auditoria]
  H -->|drift/erro| C
```

## 2. Versionamento de dados

`scripts/build_kb.py` copia os datasets para `data/bruto/` e registra em
`data/knowledge/kb.json` (campo `meta.datasets`) o tamanho e o SHA-256 de cada arquivo.
Qualquer alteracao de dados muda o hash, que aparece tambem em `run.json`.

```powershell
python scripts/build_kb.py --origem C:\caminho\perai_burnout_dezembro
```

## 3. Treino e rastreamento de experimentos

`scripts/train_model.py`:

1. carrega o dataset CID-11 e (opcionalmente) o de confusao com rotulos harmonizados;
2. faz divisao estratificada treino/validacao/teste (70/15/15);
3. ajusta IDF no treino, treina o MLP com Adam, L2, pesos de classe e early stopping;
4. grava `data/artifacts/metrics.json`, `run.json`, `registry.json` e `docs/modelo_card.md`.

`run.json` guarda:

- `git_commit`, `seed`, hiperparametros;
- SHA-256 do dataset e do artefato;
- metricas de teste.

`registry.json` e o catalogo de versoes (acuracia, F1, hash, flag `promovido`). A promocao
de uma versao e uma decisao manual documentada no card.

Reproducao:

```powershell
$env:PYTHONHASHSEED = "42"    # hash de ngramas e estavel (MD5), mas mantemos por disciplina
python scripts/train_model.py --epochs 80 --seed 42
```

## 4. Gate de avaliacao

`scripts/evaluate.py` mede:

- acuracia e F1 macro por classe no holdout;
- **vazamento de template** (proporcao de relatos de teste com n-grama de 8 palavras no treino);
- **vies** por comprimento do relato e por presenca de termos ocupacionais;
- **generalizacao externa** (treino apenas no CID-11, teste no corpus de confusao).

Resultado atual (documentado em `docs/avaliacao_modelo.md`):

| Metrica | Valor |
| --- | ---: |
| Acuracia no holdout (dados sinteticos) | 1,00 |
| F1 macro | 1,00 |
| Vazamento de n-grama treino-teste | 82% |
| Acuracia externa (CID-11 -> confusao) | 0,416 |
| Baseline (classe majoritaria) | 0,40 |

**Gate adotado:** o modelo so pode ser promovido se (a) o card registrar a avaliacao externa,
(b) o F1 macro no holdout nao cair mais de 10% em relacao a versao em producao e (c) os
vieses por comprimento/contexto nao tiverem diferenca maior que 10 pontos percentuais.
Como o numero interno e inflado por templates, o gate oficial do MVP e o **desempenho da
triagem hibrida** (testes de fluxo), nao o do classificador isolado.

## 5. Testes automatizados

```powershell
python -m unittest discover -s tests -v
```

107 testes cobrem normalizacao, recusa de identificadores (incluindo CRP), PDF (limites,
arquivo sem texto e geracao do relatorio), autenticacao (cadastro, login, hash de senha,
sessoes e limite de tentativas), convite do
paciente (token, expiracao, uso unico), vetorizacao, lexicos, risco/dependencia,
apuracao BAT/CBI, metricas da rede, persistencia, base de conhecimento, fluxo ponta a ponta
(decisao, bloqueio por consentimento, limite de relatos, relatorio) e recusa de instrumento
nao indicado. Um smoke test HTTP esta em `scripts/smoke_api.py`.

## 6. Deploy local

```powershell
$site = "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages"
$env:PYTHONPATH = "src;$site"
python -m uvicorn perai.api:app --host 127.0.0.1 --port 8090
```

- `GET /docs` expoe o OpenAPI gerado pelo FastAPI.
- Interface web em `/`.
- **Acesso**: `/cadastrar` cria o psicologo (codigo + senha); `/entrar` autentica e abre
  sessao. Credenciais ficam em `data/psicologos.json` (hash + salt, ignorado pelo Git).
- **Persistencia**: padrao em memoria (sem retencao); `PERAI_PERSISTIR=1` grava em
  `data/casos`. O modo ativo aparece em `GET /health` (`persistencia`).
- Configuracao por variaveis: `PERAI_LLM_PROVIDER`, `PERAI_LLM_MODEL`,
  `PERAI_LLM_BASE_URL`, `PERAI_LLM_API_KEY`, `PERAI_LLM_TIMEOUT`, `PERAI_CUSTO_1K`.
  Padrao local: Ollama com `qwen3:1.7b` (sem "thinking", 350 tokens, timeout 120 s).

**Rollback:** manter as ultimas N versoes em `data/artifacts/` e trocar `modelo_burnout.npz`
pelo artefato anterior; o `registry.json` registra hash e metricas de cada uma.

## 7. Monitoramento

`src/perai/monitor.py` expoe:

- contadores: `cadastros`, `logins`, `casos_abertos`, `casos_triados`, `respostas_paciente`, `testes_aplicados`, `relatorios_gerados`,
  `llm_chamadas`, `llm_erros`, `llm_fallback`, `llm_tokens`, `llm_custo_usd`;
- histogramas: `llm_latencia_ms` (media, p50, p95, max).

`GET /metrics` responde em formato Prometheus. Alertas sugeridos:

| Sinal | Limiar | Acao |
| --- | --- | --- |
| p95 de latencia da triagem | > 2 s | investigar carga/GC do processo |
| taxa de fallback de LLM | > 30% | checar Ollama/rede; manter templates |
| custo/100 casos | > orcamento | reduzir `PERAI_LLM_MAX_TOKENS` |
| casos `risco_agudo` sem relatorio | > 0 por 1 h | verificar adesao ao protocolo |

Drift: comparar distribuicoes de comprimento, cobertura de termos e proporcao de `sim` na
triagem com a referencia do treino; reavaliar quando a proporcao de `sim` desviar mais de
15 pontos percentuais por duas semanas.

## 8. Seguranca e segregacao

- Casos salvos localmente em JSON pseudonimizado (apenas codigos + relato); auditoria
  append-only em JSONL.
- Sem upload automatico para terceiros: o LLM so e chamado se configurado, e apenas com a
  sintese da triagem (nao com o relato integral).
- Backlog: cifra em repouso (AES-GCM), controle de acesso por papel, retencao configuravel
  e expurgo automatizado.

## 9. Custos

- Treino e inferencia locais: custo de CPU apenas (segundos por execucao).
- LLM opcional: custo rastreado por tokens estimados e tarifa configuravel
  (`PERAI_CUSTO_1K`); o modo offline tem custo zero.
