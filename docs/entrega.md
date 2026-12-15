# Entrega - Challenge final (semanas 7 e 8)

Mapa entre os requisitos do challenge e as evidencias no repositorio.

## Checklist

| Requisito | Status | Evidencia |
| --- | --- | --- |
| Pelo menos 2 agentes trabalhando juntos | OK | `src/perai/agentes.py` - `AgenteTriagem`, `AgenteAvaliacao`, `AgenteRelatorio` coordenados pelo `Orquestrador`, com `trace` por etapa |
| Base de conhecimento | OK | `data/knowledge/kb.json` (3000 relatos + 500 diferenciais + 500 casos de risco + 14 trechos citados), indice TF-IDF em `src/perai/knowledge.py` |
| MLOps | OK | `scripts/build_kb.py`, `train_model.py`, `evaluate.py`; `run.json`, `registry.json`, metricas Prometheus em `/metrics`; `docs/mlops.md` |
| Rede neural simples construida e testada | OK | MLP em NumPy (`src/perai/nn.py`), treino com Adam/early stopping, 107 testes, avaliacao em `docs/avaliacao_modelo.md` |
| API usada pelos agentes | OK | Cliente de LLM (`src/perai/llm.py`, Ollama/OpenAI + fallback) chamado pelo `AgenteRelatorio`; API REST (`src/perai/api.py`) com OpenAPI em `/docs` |
| Ferramenta de versionamento | OK | repositorio Git com historico; `run.json` registra commit, seed e SHA-256 de dataset e artefato |
| Solucao etica e explicavel | OK | `docs/etica_lgpd.md`; consentimento, recusa de identificadores, avisos, explicacoes por token, probabilidades e fontes |
| 1 resource com ate 2 anos | OK | Resolucao CFP no 9/2024, Guia CFP de IA (2025) e Nota publica CFP (2026); CID-11 (2022/2024) |
| Acesso controlado | OK | cadastro/login do psicologo (`web/cadastrar.html`, `web/entrar.html`, `src/perai/auth.py`) com senha em PBKDF2 e isolamento por caso |
| Relatos em PDF | OK | upload opcional em base64, extracao em memoria (`src/perai/pdf.py`) e descarte do arquivo |
| Testes respondidos pelo paciente | OK | link unico `/teste/<token>`, pagina `web/teste.html`, registro em `registrar_respostas` |
| Relatorio final em PDF | OK | `?formato=pdf` com gerador local (`src/perai/pdf_relatorio.py`), download e confirmacao na UI |
| MVP funcional | OK | API + interface web + CLI + demo; fluxo completo validado no smoke test |

## Como demonstrar em 3 minutos

```powershell
$site = "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages"
$env:PYTHONPATH = "src;$site"
python scripts/build_kb.py
python scripts/train_model.py
python scripts/evaluate.py
python scripts/demo.py
python -m uvicorn perai.api:app --port 8090
```

1. Abra <http://127.0.0.1:8090>, clique em **Criar codigo e senha** e cadastre um psicologo.
2. Cole dois relatos de burnout (ou anexe um PDF) e mostre a decisao `prosseguir_testes`,
   o score composto e os tokens explicativos.
3. Mostre que o relatorio esta **bloqueado (409)** e que o sistema gerou um **link do paciente**.
4. Abra o link em outra aba, responda o BAT e volte: o caso passa a `testes_aplicados`.
5. Gere o relatorio final e use **Salvar como... (PDF)** para escolher a pasta/nome (ou
   **Baixar PDF**): mostre o cruzamento relato x teste, as cautelas e a confirmacao de
   salvamento.
6. Repita com um relato de luto: o sistema redireciona para investigar outras condicoes.
7. Repita com ideacao suicida: o fluxo e interrompido com protocolo.
8. Abra `/metrics` para latencia/custo e `/docs` para o contrato da API.

## Decisoes que sustentam a entrega

- **Triagem hibrida** (modelo + casos semelhantes + regras CID-11) porque os dados sao
  sinteticos e template-driven (82% de vazamento de n-grama; acuracia externa 41,6%).
- **LLM opcional**: o sistema funciona 100% offline; quando ha LLM, ele apenas redige a
  narrativa, mantendo decisoes auditaveis.
- **Condicao de bloqueio ocupacional**: sem vinculo com trabalho, nao se aplica instrumento
  de burnout (CID-11 QD85).
- **Risco antes de tudo**: sinal de risco alto interrompe o fluxo e prioriza protocolo.
- **Privacidade por padrao**: casos ficam em memoria; gravar em disco exige
  `PERAI_PERSISTIR=1` e o modo ativo aparece em `/health`.
- **Acesso autenticado**: senha com hash PBKDF2 + salt, sessao `HttpOnly` e cada psicologo
  so enxerga os proprios casos.
- **Sem cruzamento precoce**: o relatorio final so existe depois das respostas do paciente;
  antes disso a API responde 409 e o caso fica em `aguardando_testes`.

## Riscos e proximos passos

1. Validar com psicologos (roteiro em `docs/testes_usuarios.md`) e recalibrar limiares.
2. Re-treinar com relatos reais anonimizados; repetir a avaliacao externa.
3. Cifra em repouso, controle de acesso e retencao automatizada.
4. Completar itens do ECB a partir do manual e checar modalidade SATEPSI.
