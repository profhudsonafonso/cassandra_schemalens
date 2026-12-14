# TABLES_FOR_ARTICLE_TPCX — TPCx-IoT, universo completo em S0–S3 (PT e EN)

`protocol_version`: S0/S1 = Step 7 (exaustivo); S2/S3 = TPCX-DL-1.1 · `machine_id`: S0/S1 = A, S2 = B, S3 = D ·
`cohort_scope=NA` · `deviation_ids` (S2/S3) = `D1;D2*;D4;D5;D6;D7;D11;D12;D13` · `source_campaign`: step07 (S0/S1);
step12 + step10 (S2/S3, D13)

**Nota padrão (PT).**
- S0/S1: protocolo exaustivo do Step 7 (máquina A, latência média, empate pelo piso A/A).
- S2/S3: TPCX-DL-1.1, com deadline lógico de 10 s e CML = média de min(t, T); empate pelo IC t de 95% da razão contra o
  melhor, no nível da repetição; S2 na máquina B e S3 na máquina D.
- As variantes já medidas no Step 10 foram reusadas depois da verificação das âncoras (R7).
- Nenhuma latência foi imputada.
- Universo = 9 implantações viáveis. Baseline e réplicas A/A ficam fora das métricas.

**Standard note (EN).**
- S0/S1: Step 7 exhaustive protocol (machine A, mean latency, A/A-floor tie).
- S2/S3: TPCX-DL-1.1, with a 10 s logical deadline and CML = mean of min(t, T); tie = 95% t interval of the ratio to
  the best at repetition level; S2 on machine B and S3 on machine D.
- Variants already measured in Step 10 were reused after an anchor check (R7).
- No latency was imputed.
- Universe = 9 viable deployments. Baseline and A/A replicas are outside the metrics.

---

## Tabela T1 (PT). Avaliação do espaço de projeto do TPCx-IoT em S0–S3 (linha da Tabela 6)

| escala | \|universo\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 no empate | top-3 | retenção de Pareto (estrita / tolerância) | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | 9 | 2 | 77,8% | 0,00% | sim | sim | sim | não | sim | 0,50 / 0,33 | 11,5% |
| S1 | 9 | 2 | 77,8% | 1,30% | não | sim | sim | não | sim | 0,40 / 0,33 | 5,5% |
| S2† | 9 | 2 | 77,8% | 1,61% | não | sim | sim | não | sim‡ | 0,29 / 0,29 | 2,4% |
| S3† | 9 | 2 | 77,8% | 0,16% | não | sim | sim | não | sim | 0,67 / 0,33 | 1,85% |

† TPCX-DL-1.1. ‡ O top-3 segue o critério histórico do Step 7; pelo critério do freeze 1.1 (algum membro do HBench
entre os 3 melhores pela R4), S2 = não (H2 é o 5º de um empate de 6 variantes) e S3 = sim.

Sensibilidade com as âncoras do Step 10: regret de 2,87% em S2 e 0,00% em S3 (Ibest = sim). Os demais indicadores não
mudam, exceto a retenção de Pareto com tolerância em S2 (0,17).

## Table T1 (EN). TPCx-IoT design-space evaluation at S0–S3 (Table 6 row)

| scale | \|universe\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 tied | top-3 | Pareto retention (strict / tolerance) | A/A floor |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S0 | 9 | 2 | 77.8% | 0.00% | yes | yes | yes | no | yes | 0.50 / 0.33 | 11.5% |
| S1 | 9 | 2 | 77.8% | 1.30% | no | yes | yes | no | yes | 0.40 / 0.33 | 5.5% |
| S2† | 9 | 2 | 77.8% | 1.61% | no | yes | yes | no | yes‡ | 0.29 / 0.29 | 2.4% |
| S3† | 9 | 2 | 77.8% | 0.16% | no | yes | yes | no | yes | 0.67 / 0.33 | 1.85% |

† TPCX-DL-1.1. ‡ Top-3 follows the historical Step 7 criterion. Under the TPCX-DL-1.1 freeze criterion (some HBench
member among the 3 best by R4), S2 = no (H2 is 5th within a 6-variant tie) and S3 = yes.

Sensitivity with Step 10 anchor values: regret 2.87% (S2) and 0.00% (S3, Ibest = yes). The other indicators are
unchanged, except tolerance Pareto retention at S2 (0.17).

---

## Tabela T2 (PT). CML por variante em S2 (B) e S3 (D), em ms, com a ordem R4 e o empate com o melhor

| variante | HBench | S2: CML | S2: R4 | S2: empate | S3: CML | S3: R4 | S3: empate |
|---|---|---|---|---|---|---|---|
| H1 `h_119222012d4e` | rank 1 | 206,01 | 7 | não | 529,48 | 7 | não |
| H2 `h_3f1449e05468` | rank 2 | 28,17 | 5 | sim | 68,90 | 2 | sim |
| h_6745 `h_6745757bf865` | | 27,89 | 2 | sim | 69,41 | 3 | sim |
| h_aba7 `h_aba788b8e7b7` | | 208,09 | 8 | não | 543,14 | 8 | não |
| h_9772 `h_977291c72920` | | 28,58 | 6 | sim | **68,79** | 1 | melhor |
| h_6276 `h_6276d5b68197` | | 27,93 | 3 | sim | 69,47 | 4 | sim |
| h_bdd6 `h_bdd6bbdce69f` | | **27,72** | 1 | melhor | 70,39 | 6 | não |
| h_b4be `h_b4bea9150d2e` | | 217,28 | 9 | não | 566,39 | 9 | não |
| h_a998 `h_a9983e2318a9` | | 28,12 | 4 | sim | 69,83 | 5 | sim |
| baseline (referência externa) | | 27,03 | — | — | 67,15 | — | — |

QCR é 100% e TR é 0% em todas as células. Origem: H1 e h_bdd6 vêm do Step 10 (D13); as demais vêm do Step 12.

## Table T2 (EN). Per-variant CML at S2 (B) and S3 (D), in ms, with R4 order and tie with the best

| variant | HBench | S2: CML | S2: R4 | S2: tie | S3: CML | S3: R4 | S3: tie |
|---|---|---|---|---|---|---|---|
| H1 `h_119222012d4e` | rank 1 | 206.01 | 7 | no | 529.48 | 7 | no |
| H2 `h_3f1449e05468` | rank 2 | 28.17 | 5 | yes | 68.90 | 2 | yes |
| h_6745 `h_6745757bf865` | | 27.89 | 2 | yes | 69.41 | 3 | yes |
| h_aba7 `h_aba788b8e7b7` | | 208.09 | 8 | no | 543.14 | 8 | no |
| h_9772 `h_977291c72920` | | 28.58 | 6 | yes | **68.79** | 1 | best |
| h_6276 `h_6276d5b68197` | | 27.93 | 3 | yes | 69.47 | 4 | yes |
| h_bdd6 `h_bdd6bbdce69f` | | **27.72** | 1 | best | 70.39 | 6 | no |
| h_b4be `h_b4bea9150d2e` | | 217.28 | 9 | no | 566.39 | 9 | no |
| h_a998 `h_a9983e2318a9` | | 28.12 | 4 | yes | 69.83 | 5 | yes |
| baseline (external reference) | | 27.03 | — | — | 67.15 | — | — |

QCR = 100% and TR = 0% in every cell. Source: H1 and h_bdd6 come from Step 10 (D13); all others come from Step 12.

---

## Tabela T3 (PT). Âncoras (R7)

| escala | âncora | Step 12 (ms) | Step 10 (ms) | desvio | limite | resultado |
|---|---|---|---|---|---|---|
| S2 (B) | H2 | 28,17 | 28,52 | −1,23% | 3% | passa |
| S2 (B) | baseline | 27,03 | 26,94 | +0,32% | 3% | passa |
| S3 (D) | H2 | 68,90 | 68,74 | +0,24% | 3% | passa |
| S3 (D) | baseline | 67,15 | 66,85 | +0,44% | 3% | passa |

## Table T3 (EN). Anchors (R7)

| scale | anchor | Step 12 (ms) | Step 10 (ms) | deviation | threshold | result |
|---|---|---|---|---|---|---|
| S2 (B) | H2 | 28.17 | 28.52 | −1.23% | 3% | pass |
| S2 (B) | baseline | 27.03 | 26.94 | +0.32% | 3% | pass |
| S3 (D) | H2 | 68.90 | 68.74 | +0.24% | 3% | pass |
| S3 (D) | baseline | 67.15 | 66.85 | +0.44% | 3% | pass |

---

## Tabela T4 (PT). Medidas físicas por grupo de projeto (faixas sobre as variantes do grupo)

| grupo | escala | CML (ms) | ingestão (s) | armazenamento (MB/nó) | maior partição (MB) | compactações por janela |
|---|---|---|---|---|---|---|
| TS3 (H2, h_6745, h_bdd6, h_9772, h_6276, h_a998) | S2 | 27,7–28,6 | 217–229 | 92,5–93,3 | 12,1–75,0 | 6 |
| séries por estação (H1, h_aba7, h_b4be) | S2 | 206–217 | 120–124 | 46,8–47,6 | 0,06–0,65 | 0 |
| TS3 | S3 | 68,8–70,4 | 590–601 | 230,4–232,6 | 30,1–322,4 | 18 |
| séries por estação | S3 | 529–566 | 326–331 | 117,2–119,2 | 0,06–0,5 | 6 |
| baseline (referência) | S2 / S3 | 27,0 / 67,1 | 118 / 319 | 45,5 / 113,0 | 129,6 / 268,7 | 0 / 6 |

## Table T4 (EN). Physical measures per design group (ranges over the group's variants)

| group | scale | CML (ms) | ingestion (s) | storage (MB/node) | largest partition (MB) | compactions per window |
|---|---|---|---|---|---|---|
| TS3 (H2, h_6745, h_bdd6, h_9772, h_6276, h_a998) | S2 | 27.7–28.6 | 217–229 | 92.5–93.3 | 12.1–75.0 | 6 |
| per-station series (H1, h_aba7, h_b4be) | S2 | 206–217 | 120–124 | 46.8–47.6 | 0.06–0.65 | 0 |
| TS3 | S3 | 68.8–70.4 | 590–601 | 230.4–232.6 | 30.1–322.4 | 18 |
| per-station series | S3 | 529–566 | 326–331 | 117.2–119.2 | 0.06–0.5 | 6 |
| baseline (reference) | S2 / S3 | 27.0 / 67.1 | 118 / 319 | 45.5 / 113.0 | 129.6 / 268.7 | 0 / 6 |
