# Avaliacao experimental - classificador de burnout

Gerado em 2026-12-13T21:41:31+00:00 | Modelo `mlp-20261213-2138`

## 1. Metricas no conjunto de teste

| Classe | Precisao | Recall | F1 | Suporte |
| --- | ---: | ---: | ---: | ---: |
| sim | 1.0 | 1.0 | 1.0 | 172 |
| nao | 1.0 | 1.0 | 1.0 | 221 |
| ambiguo | 1.0 | 1.0 | 1.0 | 131 |

- Acuracia: **1.0**
- F1 macro: **1.0**
- Matriz de confusao: `[[172, 0, 0], [0, 221, 0], [0, 0, 131]]`

## 2. Vazamento de template

- Testes com n-grama de 8 palavras presente no treino: **82%**
  (432/524)
- Os datasets do projeto foram gerados a partir de molduras de frase repetidas. Isso
  explica a acuracia proxima de 100% e significa que as metricas internas **nao estimam**
  desempenho em relatos reais.

## 3. Generalizacao externa

- Treino: dataset_cid11_burnout.csv (somente)
- Avaliacao: dataset_confusao_diagnostica.csv (rotulos harmonizados)
- Acuracia: **0.416** | F1 macro: **0.3599**
- Distribuicao prevista: `{'sim': 19, 'nao': 216, 'ambiguo': 265}`

A queda de desempenho em corpus com linguagem diferente confirma que o modelo aprendeu molduras do dataset de treino, nao o construto clinico.

## 4. Vies e robustez

### 4.1 Comprimento do relato

| Faixa | N | Acuracia |
| --- | ---: | ---: |
| q1 (n=113) | ~8.2 palavras | 1.0 |
| q2 (n=133) | ~10.4 palavras | 1.0 |
| q3 (n=126) | ~12.5 palavras | 1.0 |
| q4 (n=152) | ~17.4 palavras | 1.0 |

### 4.2 Presenca de termos ocupacionais

| Faixa | N | Acuracia |
| --- | ---: | ---: |
| com_termos_de_trabalho | 165 | 1.0 |
| sem_termos_de_trabalho | 359 | 1.0 |

### 4.3 Vies demografico

Os datasets nao trazem genero, raca/etnia, idade ou regiao; nao e possivel auditar vies demografico. Auditoria futura deve coletar metadados minimos.

## 5. Conclusao

O classificador e um **demonstrador tecnologico**. A triagem final do MVP combina o
modelo (peso 0,40), a recuperacao de casos semelhantes (0,25) e regras lexicais de
criterios CID-11 (0,35), justamente para reduzir a dependencia de um modelo treinado em
dados sinteticos. Antes de uso assistencial, e necessario re-treinar com relatos reais
anonimizados, validar com psicologos e repetir esta avaliacao.
