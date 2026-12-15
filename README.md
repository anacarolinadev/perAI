# perAI - apoio à identificação de burnout (MVP)

Sistema de **apoio à decisão** para psicólogos: recebe de 1 a 3 relatos clínicos do mesmo
paciente (texto ou PDF), verifica se o quadro é compatível com suspeita de burnout
(CID-11, QD85), indica e apura testes psicológicos (BAT, CBI-Br), sinaliza risco suicida e
dependência, e produz um **relatório final** cruzando relatos e respostas do paciente.

> Ferramenta de apoio. Não realiza diagnóstico, não prescreve conduta e não substitui a
> avaliação de psicólogo(a) habilitado(a). CRP não é coletado.

---

## 1. O que o sistema faz

```
psicólogo se cadastra (código + senha) ou entra
        │
        ▼
1–3 relatos (texto digitado e/ou PDF anexado)
        │
        ▼
triagem: burnout? risco? dependência? hipóteses alternativas?
        │
        ├── sem suspeita ─────────────► relatório parcial (sem testes)
        │
        ├── risco alto ───────────────► protocolo + encaminhamento psiquiátrico
        │
        └── suspeita + vínculo ───────► link /teste/<token> para o paciente
                                              │
                                              ▼
                                   paciente responde BAT/CBI-Br
                                              │
                                              ▼
                                   relatório final (relato × testes) + PDF
```

- O paciente **não** responde pelo sistema do psicólogo: recebe um link único, com validade
  de 7 dias e uso único.
- Antes das respostas, o relatório final fica bloqueado (HTTP 409).
- Casos ficam **em memória** por padrão (sem retenção). `PERAI_PERSISTIR=1` grava em
  `data/casos` (texto anonimizado, sem cifra).

---

## 2. Requisitos

| Item | Necessário? | Observação |
| --- | --- | --- |
| Windows 10/11 + PowerShell | sim (script) | Linux/macOS: use os comandos manuais |
| Python **3.11+** (testado com 3.12) | sim | marque “Add Python to PATH” |
| 4 GB de RAM | recomendado | 8 GB para rodar o LLM local com folga |
| Navegador (Chrome/Edge recomendado) | sim | Firefox/Safari funcionam, com fallback de download |
| Ollama + `qwen3:1.7b` (~1,4 GB) | opcional | sem ele, a narrativa usa template |
| Espaço em disco | ~1 GB (projeto) | + 1,4 GB se baixar o modelo |

Dependências Python (instaladas pelo script se faltarem):

```
numpy  fastapi  uvicorn  pydantic  pypdf
```

---

## 3. Instalação rápida (script único)

Abra o PowerShell na pasta do projeto e rode:

```powershell
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
```

O script:

1. verifica o Python e as bibliotecas (instala via `pip` se necessário);
2. detecta o runtime do DSH, se existir, e ajusta o `PYTHONPATH`;
3. constrói a base de conhecimento (`data/knowledge/kb.json`) se estiver faltando;
4. treina o modelo (`data/artifacts/modelo_burnout.npz`) se estiver faltando;
5. verifica o Ollama e o modelo `qwen3:1.7b` (baixa apenas com `-BaixarModelo`);
6. sobe o servidor em segundo plano, abre o navegador em `/cadastrar` e mostra o PID.

Opções:

```powershell
.\iniciar.ps1 -Porta 8091          # outra porta
.\iniciar.ps1 -SemNavegador        # não abre o navegador
.\iniciar.ps1 -BaixarModelo        # baixa qwen3:1.7b se estiver faltando
.\iniciar.ps1 -PrimeiroPlano       # roda no terminal (mostra logs; Ctrl+C para parar)
```

Para parar o servidor iniciado em segundo plano:

```powershell
Stop-Process -Id <PID>             # o PID é mostrado ao final do script
# ou
Get-Process python | Stop-Process  # cuidado: encerra outros processos Python
```

Depois acesse:

- **Cadastro:** <http://127.0.0.1:8090/cadastrar>
- **Login:** <http://127.0.0.1:8090/entrar>
- **App:** <http://127.0.0.1:8090/>
- **API (OpenAPI):** <http://127.0.0.1:8090/docs>

> `run.ps1` continua existindo como atalho para `iniciar.ps1`.

---

## 4. Instalação manual (passo a passo)

### 4.1 Dependências

```powershell
python -m pip install -r requirements.txt
```

No ambiente DSH (Python empacotado), use o `site-packages` do runtime:

```powershell
$site = "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages"
$env:PYTHONPATH = "src;$site"
```

### 4.2 Base de conhecimento

Os datasets já estão em `data/bruto/`. O script copia do projeto original se disponível, ou
usa a cópia local:

```powershell
python scripts/build_kb.py
# ou, se tiver a pasta original:
python scripts/build_kb.py --origem C:\caminho\perai_burnout_dezembro
```

Gera `data/knowledge/kb.json` (relatos rotulados, diferenciais, risco e trechos citados).

### 4.3 Modelo

```powershell
python scripts/train_model.py
```

Gera `data/artifacts/modelo_burnout.npz`, `metrics.json`, `run.json`, `registry.json` e o
model card em `docs/modelo_card.md`.

### 4.4 Avaliação (opcional)

```powershell
python scripts/evaluate.py
```

Gera `docs/avaliacao_modelo.md` com métricas, vazamento de template e viés.

### 4.5 Servidor

```powershell
python -m uvicorn perai.api:app --host 127.0.0.1 --port 8090
```

Para acesso na rede local (cuidado: HTTP sem criptografia):

```powershell
python -m uvicorn perai.api:app --host 0.0.0.0 --port 8090
```

### 4.6 LLM (opcional)

```powershell
ollama pull qwen3:1.7b
$env:PERAI_LLM_PROVIDER = "auto"
$env:PERAI_LLM_MODEL = "qwen3:1.7b"
python -m uvicorn perai.api:app --host 127.0.0.1 --port 8090
```

Sem Ollama/modelo, o sistema funciona e usa o **template determinístico**.

---

## 5. Primeiro acesso

1. Abra `/cadastrar` e crie um **código de psicólogo** (3–32 caracteres: letras, números,
   `.`, `-`, `_`) e uma **senha** (mínimo 8 caracteres).
2. O cadastro já abre a sessão (cookie `HttpOnly`, 8 horas).
3. O sistema **não aceita CRP** em código, relato ou PDF.
4. Para sair: botão **Sair** no topo.

Credenciais ficam em `data/psicologos.json` (código + salt + hash PBKDF2; nunca a senha em
texto puro). Esse arquivo é ignorado pelo Git.

---

## 6. Como usar o fluxo

1. **Código do paciente** (ex.: `PAC-0001`).
2. Escreva de 1 a 3 relatos ou anexe PDFs (opcional; até 5 MB e 10 páginas por arquivo).
3. Marque o consentimento e clique em **Analisar relatos**.
4. Resultado da triagem:
   - **Prosseguir com testes:** aparece o **link do paciente**;
   - **Investigar outras condições:** relatório parcial com diferenciais;
   - **Risco agudo:** protocolo imediato + encaminhamento psiquiátrico.
5. Envie o link ao paciente; ele responde BAT/CBI-Br sem login.
6. Clique em **Verificar respostas** e depois **Gerar relatório final**.
7. Baixe o PDF:
   - **Salvar em pasta do computador** (via servidor; escolhe `Downloads`, `Documentos`,
     `Desktop` ou `data/relatorios`);
   - **Baixar PDF** (download do navegador);
   - **Salvar como… (navegador)** (Chrome/Edge; pode ser bloqueado por política).

---

## 7. API (v1)

Rotas autenticadas por cookie de sessão (`/v1/casos*`); cada psicólogo acessa só os próprios
casos.

| Método | Rota | Descrição |
| --- | --- | --- |
| POST | `/v1/auth/registrar` | cria acesso (código + senha) |
| POST | `/v1/auth/login` | autentica |
| POST | `/v1/auth/logout` | encerra sessão |
| GET | `/v1/auth/eu` | código autenticado |
| GET | `/health` | status, persistência, privacidade, LLM |
| GET | `/metrics` | métricas Prometheus |
| GET | `/v1/instrumentos` | instrumentos e subescalas |
| GET | `/v1/instrumentos/{id}` | itens completos |
| POST | `/v1/casos` | abre caso (relatos texto e/ou PDF base64) |
| POST | `/v1/casos/{id}/convite` | cria/reaproveita link do paciente |
| GET | `/v1/casos` | lista casos do psicólogo |
| GET | `/v1/casos/{id}` | caso completo |
| POST | `/v1/casos/{id}/testes` | apura testes manualmente |
| GET | `/v1/publico/testes/{token}` | itens para o paciente |
| POST | `/v1/publico/testes/{token}` | respostas do paciente (uso único) |
| GET | `/teste/{token}` | página pública do questionário |
| GET | `/v1/casos/{id}/relatorio?formato=md\|json\|pdf` | relatório |
| POST | `/v1/casos/{id}/relatorio/pdf/salvar` | grava PDF em pasta local |
| GET | `/v1/casos/{id}/relatorio?...&download=true` | anexo (`Content-Disposition`) |

Exemplo:

```powershell
$corpo = @{
  relatos = @("Há meses me sinto exausto de tanto trabalhar e já não vejo sentido no que faço.")
  consentimento = $true
  codigo_paciente = "PAC-0001"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8090/v1/casos `
  -ContentType "application/json; charset=utf-8" -Body $corpo
```

---

## 8. Testes

```powershell
python -m unittest discover -s tests -v
```

**107 testes** cobrem: normalização, recusa de identificadores/CRP, PDF, autenticação,
convite do paciente, instrumentos, fluxo completo, persistência e geração de PDF. Os testes
forçam o LLM em modo offline para serem rápidos e determinísticos.

Smoke test HTTP (com servidor no ar):

```powershell
python scripts/smoke_api.py
```

---

## 9. Variáveis de ambiente

| Variável | Padrão | Efeito |
| --- | --- | --- |
| `PERAI_PERSISTIR` | `0` | `1` grava casos em `data/casos` (sem cifra) |
| `PERAI_LLM_PROVIDER` | `auto` | `auto`, `ollama`, `openai`, `offline` |
| `PERAI_LLM_MODEL` | `qwen3:1.7b` | modelo do Ollama/OpenAI |
| `PERAI_LLM_BASE_URL` | `http://127.0.0.1:11434` | endpoint |
| `PERAI_LLM_API_KEY` | vazio | chave para OpenAI-compatível |
| `PERAI_LLM_TIMEOUT` | `120` | segundos |
| `PERAI_LLM_MAX_TOKENS` | `350` | tamanho da narrativa |
| `PERAI_CUSTO_1K` | `0.0` | custo estimado/1k tokens |
| `PERAI_SESSAO_HORAS` | `8` | duração da sessão |
| `PERAI_CREDENCIAIS` | `data/psicologos.json` | arquivo de credenciais |
| `PERAI_PDF_MAX_BYTES` | `5242880` | limite por PDF |
| `PERAI_PDF_MAX_PAGINAS` | `10` | páginas por PDF |
| `PERAI_CONVITE_DIAS` | `7` | validade do link do paciente |

Exemplo:

```powershell
$env:PERAI_LLM_PROVIDER = "offline"
$env:PERAI_PERSISTIR = "0"
```

---

## 10. Estrutura do projeto

```
src/perai/          pacote principal (triagem, agentes, auth, PDF, API, monitor)
scripts/            build_kb, train_model, evaluate, demo, smoke_api
tests/              107 testes (unittest)
data/bruto          datasets originais (com hash)
data/knowledge      base de conhecimento gerada
data/artifacts      modelo, métricas, run, registry
data/casos          casos persistidos (só com PERAI_PERSISTIR=1)
web/                cadastrar.html, entrar.html, teste.html, index.html
docs/               arquitetura, MLOps, ética/LGPD, testes com usuários, avaliação
iniciar.ps1         script único de preparação + execução
run.ps1             atalho para iniciar.ps1
```

---

## 11. Solução de problemas

**“Python não encontrado”**
Instale Python 3.11+ e marque “Add Python to PATH”; reabra o PowerShell.

**“Dependências ausentes” / pip sem internet**
Rode `python -m pip install -r requirements.txt` com rede. No DSH, use o `PYTHONPATH` com o
`site-packages` do runtime (seção 4.1).

**“Modelo ausente”**
Rode `python scripts/train_model.py` (ou `.\iniciar.ps1`).

**“Base de conhecimento ausente”**
Rode `python scripts/build_kb.py` (ou `.\iniciar.ps1`).

**“Ollama não encontrado” / “modelo não instalado”**
O sistema funciona sem LLM. Para ativar: `ollama pull qwen3:1.7b` e reinicie o servidor.
Confira em `GET /v1/llm/status`.

**Porta 8090 ocupada**
Use `.\iniciar.ps1 -Porta 8091` ou encerre o processo anterior.

**Download do PDF sai com 0 byte ou “não foi possível gravar”**
O navegador bloqueou a gravação. Use **Salvar em pasta do computador** (servidor) ou
**Baixar PDF**. Em ambiente restrito, o servidor só grava dentro do projeto
(`data/relatorios`); para gravar em `Downloads`/`Documentos`, rode `.\iniciar.ps1` em um
terminal normal.

**Esqueci a senha**
Apague `data/psicologos.json` (some todos os cadastros) e reinicie; cadastre-se de novo.
Não há recuperação de senha no MVP.

**Casos/links desapareceram**
O padrão é **sem retenção** (memória). Reiniciar o servidor apaga casos e invalida links.
Para manter, defina `PERAI_PERSISTIR=1` antes de iniciar (dados sensíveis sem cifra).

**Erro de execução de script no PowerShell**
Use `powershell -ExecutionPolicy Bypass -File .\iniciar.ps1`.

---

## 12. Privacidade e LGPD

- Identificação apenas por **código de paciente** e **código de psicólogo**.
- CPF, CNPJ, cartão, telefone, e-mail, @, URL e **CRP** são recusados na entrada (HTTP 400).
- PDFs são lidos em memória e descartados; o binário não é gravado.
- Casos sem retenção por padrão; auditoria em memória.
- Sessão com cookie `HttpOnly`/`SameSite=Lax`; senha com PBKDF2 + salt.
- LLM opcional recebe apenas a síntese numérica (não o relato integral).

Detalhes em [docs/etica_lgpd.md](docs/etica_lgpd.md).

---

## 13. Limitações e referências

- Os datasets são **sintéticos e baseados em molduras de frase**; a acurácia interna é
  inflada (vazamento de template) e cai para ~0,42 em corpus externo. Por isso a triagem é
  híbrida (modelo + casos semelhantes + regras).
- O sistema **não fecha diagnóstico**; o CRP é de uso exclusivo do psicólogo no documento
  final validado por ele.
- Áudio/transcrição não fazem parte do MVP; o relato é o texto fornecido pelo profissional.

Referências: CID-11 (QD85), Schaufeli et al. (2020) para o BAT, Rocha et al. (2020) para o
CBI-Br, Tamayo & Troccoli (2009) para a ECB, Resolução CFP nº 9/2024, Guia CFP de IA (2025)
e Nota Pública CFP (2026).
