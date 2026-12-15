# Plano de testes com usuarios - perAI

Objetivo: avaliar se psicologos conseguem usar o MVP para triar relatos, aplicar testes e
interpretar o relatorio parcial, identificando problemas de usabilidade, confianca e
adequacao ao fluxo clinico.

## 1. Desenho do estudo

| Item | Definicao |
| --- | --- |
| Publico | psicologos(as) com registro ativo, experiencia em avaliacao psicologica ou saude do trabalhador |
| Amostra | 5 a 8 participantes (piloto com 2 antes da rodada principal) |
| Sessao | 60 min, remota, com observacao e think-aloud |
| Dados | casos sinteticos (nenhum dado real de paciente) |
| Instrumentos | roteiro de tarefas, SUS (10 itens), questionario aberto e entrevista semiestruturada |
| Analise | metricas de tarefa + SUS + analise tematica das falas |

O estudo nao usa dados de pacientes: os casos sao sinteticos e anonimizados, eliminando a
necessidade de consentimento de titulares. Participantes assinam termo de consentimento
para gravar audio/tela.

## 2. Tarefas

1. **Triagem de burnout** - inserir dois relatos de um caso tipico, obter a decisao e
   explicar em voz alta por que o sistema sugeriu prosseguir.
2. **Relato em PDF** - anexar um PDF de relato e verificar se a triagem acontece igual a do
   texto digitado; avaliar a clareza do aviso de que o arquivo nao e armazenado.
3. **Caso com hipotese alternativa** - inserir relato de luto e verificar se o sistema
   redireciona a investigacao; avaliar se a justificativa e compreensivel.
4. **Link do paciente** - gerar o link, abrir em outra aba, responder o BAT como paciente e
   voltar ao sistema; verificar se o relatorio final e liberado so depois das respostas.
5. **Risco e dependencia** - inserir relato com sinais de dependencia e verificar o
   encaminhamento psiquiatrico sugerido.
6. **Leitura do relatorio** - localizar limitacoes, fontes e o cruzamento relato x teste.
7. **Caso de risco** - inserir relato com ideacao e verificar se o protocolo e claro e
   prioritario.

## 3. Metricas

| Metrica | Meta |
| --- | --- |
| Sucesso na tarefa (sem ajuda) | >= 80% |
| Tempo medio por tarefa | <= 5 min |
| Erros criticos (ex.: ignorar alerta de risco) | 0 |
| SUS | >= 75 |
| Concordancia "eu usaria no meu fluxo" | >= 70% |
| Clareza do aviso de nao-diagnostico | >= 90% |

Registrar tambem: duvidas recorrentes, sugestoes e trechos em que o participante discordou da
decisao do sistema (insumo para recalibrar limiares).

## 4. Roteiro da sessao

1. Boas-vindas, consentimento e gravacao (5 min).
2. Contexto do projeto e limites do sistema (5 min) - reforcar que e apoio, nao diagnostico.
3. Cadastro e login (5 min) - criar um codigo de psicologo e senha e entrar no sistema.
4. Tarefas 1-7 em think-aloud (35 min).
5. SUS e questoes abertas (10 min).
6. Entrevista semiestruturada (10 min):
   - O que faria diferenca na sua confianca na ferramenta?
   - Em que momento do atendimento voce usaria?
   - O que te faria **nao** usar?
   - O relatorio esta adequado para compartilhar com o paciente? Por que?

## 5. Formulario (pos-teste)

**Dados do participante**: tempo de formacao, area de atuacao, familiaridade com IA (1-5).

**SUS (1 = discordo totalmente, 5 = concordo totalmente)** - 10 itens padrao, invertendo os
itens 3, 5, 7 e 9 no calculo.

**Avaliacao por tarefa** (1-5): facilidade, clareza da justificativa, confianca na decisao,
utilidade do relatorio.

**Abertas**:

1. O que mais ajudou na triagem?
2. O que gerou duvida ou desconfianca?
3. O aviso de que a ferramenta nao diagnostica ficou claro? Como melhorar?
4. Voce usaria este sistema? Em que condicoes?
5. Sugestoes de melhoria (prioridade alta/media/baixa).

## 6. Consentimento (modelo)

> Voce esta sendo convidado(a) a participar de um teste de usabilidade de uma ferramenta
> academica de apoio a triagem de burnout. A sessao dura cerca de 60 minutos e sera gravada
> (audio e tela) para analise interna. Nao serao usados dados reais de pacientes; todos os
> casos sao sinteticos. Sua participacao e voluntaria e voce pode interromper a qualquer
> momento sem prejuizo. Os registros serao armazenados por ate 12 meses e usados apenas para
> melhorar o sistema, sem identificacao individual nas publicacoes. Ao continuar, voce
> concorda com estes termos.

## 7. Riscos e cuidados

- Nao apresentar o sistema como diagnostico; reforcar limites antes de cada tarefa.
- Casos de risco sao ficticios; se o participante se sentir desconfortavel, pausar.
- Nao coletar dados de pacientes reais durante o piloto.
- Gravar apenas com consentimento; armazenar em diretorio restrito.

## 8. Tabela de resultados (preencher apos a rodada)

| Participante | Perfil | T1 | T2 | T3 | T4 | T5 | T6 | SUS | Observacoes |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: | --- |
| P1 | | | | | | | | | |
| P2 | | | | | | | | | |
| P3 | | | | | | | | | |
| P4 | | | | | | | | | |
| P5 | | | | | | | | | |

**Sintese (a preencher)**: media SUS, taxa de sucesso, erros criticos, temas recorrentes,
backlog priorizado.

## 9. Plano de analise

1. Consolidar sucesso/tempo por tarefa e SUS.
2. Codificar falas em temas (confianca, explicabilidade, fluxo, risco, linguagem).
3. Priorizar ajustes por impacto x esforco.
4. Recalibrar limiares da triagem se houver discordancia clinica recorrente.
5. Registrar as mudancas no `docs/avaliacao_modelo.md` e no historico do repositorio.
