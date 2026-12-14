# TABLES FOR ARTICLE — Step 13 (universo completo, todas as escalas)

Fontes: `STEP13_FINAL_REPORT.md`; `step12_tpcx_final_report/TABLES_FOR_ARTICLE_TPCX.md`;
`step12_tsbs_final_report/TABLES_FOR_ARTICLE_TSBS.md`; Step 11, Tabela 1 (S0/S1, IoT S0–S3); Step 8D,
`tab:8d-par` (tolerância de Pareto em S0/S1).

## Tabela F1 (PT). Avaliação do espaço de projeto em todas as escalas (Tabela 6 do artigo IS)

| benchmark | escala | \|universo\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 no empate | top-3 | Pareto estrita / tolerância | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IoT | S0 | 3 | 1 | 66,7% | 0,00% | sim | sim | sim | sim | sim | 0,50 / 1,00 | 1,5% |
| IoT | S1 | 3 | 1 | 66,7% | 0,00% | sim | sim | sim | sim | sim | 1,00 / 1,00 | 1,0% |
| IoT | S2 | 3 | 1 | 66,7% | 0,00% | sim | sim | sim | sim | sim | 1,00 / 1,00 | 1,4% |
| IoT | S3 | 3 | 1 | 66,7% | 0,00% | sim | sim | sim | sim | sim | 1,00 / 1,00 | 0,8% |
| TPCx-IoT | S0 | 9 | 2 | 77,8% | 0,00% | sim | sim | sim | não | sim | 0,50 / 0,33 | 11,5% |
| TPCx-IoT | S1 | 9 | 2 | 77,8% | 1,30% | não | sim | sim | não | sim | 0,40 / 0,33 | 5,5% |
| TPCx-IoT | S2ᵃ | 9 | 2 | 77,8% | 1,61% | não | sim | sim | não | sim | 0,29 / 0,29 | 2,4% |
| TPCx-IoT | S3ᵃ | 9 | 2 | 77,8% | 0,16% | não | sim | sim | não | sim | 0,67 / 0,33 | 1,85% |
| TSBS natural | S0 | 24 | 5 | 79,2% | 1,37% | não | sim | sim | sim | sim | 0,00 / 0,00 | 4,6% |
| TSBS natural | S1 | 24 | 5 | 79,2% | 1,23% | não | sim | sim | sim | sim | 0,00 / 0,00 | 2,6% |
| TSBS natural | S2ᵇ | 24 | 5 | 79,2% | 0,74% | não | sim | sim | sim | sim | 0,33 / 0,00 | 1,95% |
| TSBS natural | S3ᶜ | 24 | 5 | 79,2% | 1,16% | não | não | sim | não | não | 0,00 / 0,00ᵈ | 0,34% |
| TSBS alinhada | S0 | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,57 / 0,67 | 3,6% |
| TSBS alinhada | S1 | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,60 / 0,50 | 3,6% |
| TSBS alinhada | S2ᵇ | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,67 / 0,50 | 4,59% |
| TSBS alinhada | S3ᶜ | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,67 / 0,50ᵈ | 0,16% |

Linhas sem marca: protocolo exaustivo do Step 7 (máquina A).
ᵃ TPCX-DL-1.1: deadline de 10 s; S2 na máquina B, S3 na D; Step 10 reusado depois de 2 âncoras (R7, todas dentro de 1,3%);
QCR = 100%.
ᵇ TSBS-DL-1.2: deadline de 60 s; máquina D; rodadas 1–6; 26 variantes medidas na mesma campanha; QCR = 100% nas 24 viáveis.
ᶜ TSBS-DL-1.1: deadline de 60 s; máquina C; 3 rodadas; QCR de 75% (natural) e de 75–87,5% (alinhada); regret secundário
(classes sem censura): 5,68% (natural) e 0,00% (alinhada).
ᵈ Pareto com 3 objetivos (leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora: B, C ou D). Com
2 objetivos (sensibilidade): 0,00 / 0,00 (natural) e 0,60 / 0,50 (alinhada).

## Table F1 (EN). Design-space evaluation at every scale (IS article Table 6)

| benchmark | scale | \|universe\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 tied | top-3 | Pareto strict / tolerance | A/A floor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IoT | S0 | 3 | 1 | 66.7% | 0.00% | yes | yes | yes | yes | yes | 0.50 / 1.00 | 1.5% |
| IoT | S1 | 3 | 1 | 66.7% | 0.00% | yes | yes | yes | yes | yes | 1.00 / 1.00 | 1.0% |
| IoT | S2 | 3 | 1 | 66.7% | 0.00% | yes | yes | yes | yes | yes | 1.00 / 1.00 | 1.4% |
| IoT | S3 | 3 | 1 | 66.7% | 0.00% | yes | yes | yes | yes | yes | 1.00 / 1.00 | 0.8% |
| TPCx-IoT | S0 | 9 | 2 | 77.8% | 0.00% | yes | yes | yes | no | yes | 0.50 / 0.33 | 11.5% |
| TPCx-IoT | S1 | 9 | 2 | 77.8% | 1.30% | no | yes | yes | no | yes | 0.40 / 0.33 | 5.5% |
| TPCx-IoT | S2ᵃ | 9 | 2 | 77.8% | 1.61% | no | yes | yes | no | yes | 0.29 / 0.29 | 2.4% |
| TPCx-IoT | S3ᵃ | 9 | 2 | 77.8% | 0.16% | no | yes | yes | no | yes | 0.67 / 0.33 | 1.85% |
| TSBS natural | S0 | 24 | 5 | 79.2% | 1.37% | no | yes | yes | yes | yes | 0.00 / 0.00 | 4.6% |
| TSBS natural | S1 | 24 | 5 | 79.2% | 1.23% | no | yes | yes | yes | yes | 0.00 / 0.00 | 2.6% |
| TSBS natural | S2ᵇ | 24 | 5 | 79.2% | 0.74% | no | yes | yes | yes | yes | 0.33 / 0.00 | 1.95% |
| TSBS natural | S3ᶜ | 24 | 5 | 79.2% | 1.16% | no | no | yes | no | no | 0.00 / 0.00ᵈ | 0.34% |
| TSBS aligned | S0 | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.57 / 0.67 | 3.6% |
| TSBS aligned | S1 | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.60 / 0.50 | 3.6% |
| TSBS aligned | S2ᵇ | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.67 / 0.50 | 4.59% |
| TSBS aligned | S3ᶜ | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.67 / 0.50ᵈ | 0.16% |

Unmarked rows: exhaustive Step 7 protocol (machine A).
ᵃ TPCX-DL-1.1: 10 s deadline; S2 on machine B, S3 on D; Step 10 reused after 2 anchors (R7, all within 1.3%); QCR = 100%.
ᵇ TSBS-DL-1.2: 60 s deadline; machine D; rounds 1–6; all 26 variants in one campaign; QCR = 100% for the 24 viable ones.
ᶜ TSBS-DL-1.1: 60 s deadline; machine C; 3 rounds; QCR 75% (natural) and 75–87.5% (aligned); secondary regret
(uncensored classes): 5.68% (natural), 0.00% (aligned).
ᵈ Three-objective Pareto (read, storage, load time calibrated by the Raw deployment of the loading machine: B, C or D).
Two-objective sensitivity: 0.00 / 0.00 (natural), 0.60 / 0.50 (aligned).

## Tabela F2 (PT) / Table F2 (EN). Cobertura final / Final coverage

| benchmark | escala / scale | status | protocolo / protocol | máquina / machine | registros medidos / measured records |
|---|---|---|---|---|---:|
| IoT | S0–S3 | COMPLETE_MEASURED_UNIVERSE | Step 7 | A | 412.200 por escala / per scale |
| TPCx | S0, S1 | COMPLETE_MEASURED_UNIVERSE | Step 7 | A | 7.200 por escala / per scale |
| TPCx | S2 | COMPLETE_MEASURED_UNIVERSE | TPCX-DL-1.1 | B | 4.800 |
| TPCx | S3 | COMPLETE_MEASURED_UNIVERSE | TPCX-DL-1.1 | D | 4.800 |
| TSBS | S0-N, S1-N | COMPLETE_MEASURED_UNIVERSE | Step 7 | A | 49.920 por escala / per scale |
| TSBS | S2-N | COMPLETE_MEASURED_UNIVERSE | TSBS-DL-1.2 | D | 32.640 (24.960 nas rodadas 1–6 / in rounds 1–6) |
| TSBS | S3-N | COMPLETE_MEASURED_UNIVERSE | TSBS-DL-1.1 | C | 12.480 |

## Tabela F3 (PT) / Table F3 (EN). Calibração entre máquinas e validação / Cross-machine calibration and validation

| verificação / check | resultado / result |
|---|---|
| R7 TPCx (âncoras / anchors) | 4/4 passam / pass (−1,23% a / to +0,44%; limite / limit 3%) |
| R8 TSBS, alinhada / aligned | validado / validated (3 rodadas / rounds: τ-b 0,905; 6: τ-b 1,0) |
| R8 TSBS, natural | limitação declarada / declared limitation (τ-b 0,43; CML dentro de / within 2,4%) |
| Piloto S1 TSBS / TSBS S1 pilot: D/C | 1,008 (natural), 1,043 (alinhada / aligned) |
| Piloto S1 TSBS / TSBS S1 pilot: D/A | 0,998 (natural), 0,997 (alinhada / aligned) |
| Piloto S1 TSBS / TSBS S1 pilot: C/A (Step 10) | 0,983 (natural), 0,952 (alinhada / aligned) |
| Replicação S2 A × D / S2 replication A × D (8 variantes / variants) | D/A 0,982 / 0,968; alinhada / aligned: mesmo melhor e empate / same best and tie set (τ-b 0,905) |
| Crescimento TSBS S2→S3 calibrado / calibrated TSBS S2→S3 growth | ≥ 2,39× (natural), ≥ 2,61× (alinhada / aligned): limites inferiores / lower bounds |

## Nota padrão / Standard note

- **PT:** "S0/S1 (e IoT S0–S3) medidos no protocolo exaustivo do Step 7; TPCx S2/S3 no TPCX-DL-1.1 (D1, D2*, D4–D7, D11–D13)
  e TSBS S2/S3 no TSBS-DL-1.2 (D1, D2*, D3, D8, D9, D11, D12, D14, D18, D19) e no TSBS-DL-1.1 (D1, D2*, D3, D8, D9,
  D11–D13, D15–D17), protocolos com deadline limitado. Os valores não são diretamente comparáveis entre os protocolos."
- **EN:** "S0/S1 (and IoT S0–S3) measured under the exhaustive Step 7 protocol; TPCx S2/S3 under TPCX-DL-1.1 (D1, D2*,
  D4–D7, D11–D13) and TSBS S2/S3 under TSBS-DL-1.2 (D1, D2*, D3, D8, D9, D11, D12, D14, D18, D19) and TSBS-DL-1.1 (D1, D2*,
  D3, D8, D9, D11–D13, D15–D17), bounded-deadline protocols. Values are not directly comparable across protocols."
