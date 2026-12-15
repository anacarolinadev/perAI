# Modelo card - classificador de compatibilidade com burnout

## Identificacao

- Nome: `modelo_burnout` (empacotado em `data/artifacts/modelo_burnout.npz`, JSON de pesos)
- Versao de referencia: `mlp-20261213-2138`
- Tipo: MLP em NumPy, 2 camadas ocultas (64 e 32), ReLU, softmax de 3 classes
- Entrada: texto do relato -> hashing de unigramas e bigramas (2048 dimensoes) + IDF
- Tarefa: `sim` / `nao` / `ambiguo` quanto a compatibilidade com suspeita de burnout (CID-11 QD85)
- Uso pretendido: sinal de apoio a triagem. Nunca decisao autonoma.

## Dados

- `dataset_cid11_burnout.csv`: 3000 relatos sinteticos (1200 nao, 1000 sim, 800 ambiguo)
- `dataset_confusao_diagnostica.csv`: 500 relatos com rotulos harmonizados (sim/nao/ambiguo)
- SHA-256 do dataset e do artefato em `data/artifacts/run.json`
- Divisao estratificada: treino 2452, validacao 524, teste 524

## Metricas

| Conjunto | Acuracia | F1 macro |
| --- | ---: | ---: |
| Teste interno (sintetico) | 1,00 | 1,00 |
| Baseline (classe majoritaria) | 0,42 | - |
| Externo (treino CID-11, teste confusao) | 0,416 | 0,360 |

No corpus externo, o recall da classe `sim` cai para 12,7% (19/150): o modelo aprendeu as
molduras do dataset de treino e quase nunca reconhece burnout com outra redacao. Este e o
principal motivo para a triagem final ser hibrida.

- Vazamento de template: 82% dos relatos de teste compartilham n-grama de 8 palavras com o treino.
- Calibracao: quase todas as previsoes ficam acima de 0,90 de confianca, inclusive quando
  erram no corpus externo; nao ha calibracao formal no MVP.

## Limitacoes

- Rotulos sinteticos e templated: metricas internas nao estimam desempenho em relatos reais.
- Nao foi treinado com genero, raca, idade ou regiao; equidade nao pode ser auditada.
- Risco suicida nao e responsabilidade deste modelo: usa regras + base de risco.
- Nao substitui BAT/CBI nem entrevista clinica; a triagem final combina modelo (0,40),
  recuperacao de casos (0,25) e regras (0,35), com bloqueio por ausencia de vinculo ocupacional.

## Etica e governanca

- Consentimento obrigatorio e recusa de identificadores diretos (CPF, CNPJ, cartao,
  telefone, e-mail, @, URL); identificacao apenas por codigos de paciente e psicologo.
- Saida com probabilidades, tokens explicativos, fontes e aviso de nao-diagnostico.
- Revisao humana obrigatoria; trilha de auditoria por caso.
- Re-treino com dados reais deve repetir `scripts/evaluate.py` e atualizar este card e
  `docs/avaliacao_modelo.md`.

## Versoes

- `mlp-20261213-2137` - treino inicial, apenas CID-11 (acuracia interna 1,00; externa 0,416).
- `mlp-20261213-2138` - treino com CID-11 + confusao harmonizada (acuracia interna 1,00).
