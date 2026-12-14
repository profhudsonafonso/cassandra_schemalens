# TABLES FOR ARTICLE — TSBS, universo completo (Step 12)

Origem dos números: `analysis/TABLE6_TSBS.csv`, `analysis/GROWTH_S2_S3.csv`, `analysis/STORAGE_PARTITIONS_S2_S3.csv`,
`../step12_tsbs_S2_full_hostD/TABLES_S2.md` e `../step12_tsbs_S3_full_hostC/TABLES_FOR_ARTICLE.md`.

## Tabela S1 (PT). Avaliação do espaço de projeto do TSBS em S0–S3 (linhas da Tabela 6)

| coorte | escala | \|universo\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 no empate | top-3 | retenção de Pareto (estrita / tolerância) | piso A/A |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| natural | S0 | 24 | 5 | 79,2% | 1,37% | não | sim | sim | sim | sim | 0,00 / 0,00 | 4,6% |
| natural | S1 | 24 | 5 | 79,2% | 1,23% | não | sim | sim | sim | sim | 0,00 / 0,00 | 2,6% |
| natural | S2† | 24 | 5 | 79,2% | 0,74% | não | sim | sim | sim | sim | 0,33 / 0,00 | 1,95% |
| natural | S3‡ | 24 | 5 | 79,2% | 1,16% | não | não | sim | não | não | 0,00 / 0,00§ | 0,34% |
| alinhada | S0 | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,57 / 0,67 | 3,6% |
| alinhada | S1 | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,60 / 0,50 | 3,6% |
| alinhada | S2† | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,67 / 0,50 | 4,59% |
| alinhada | S3‡ | 24 | 5 | 79,2% | 0,00% | sim | sim | sim | sim | sim | 0,67 / 0,50§ | 0,16% |

S0/S1: protocolo exaustivo do Step 7 (máquina A). † TSBS-DL-1.2: deadline lógico de 60 s, CML = média de min(t, T),
empate pelo bootstrap pareado sobre 5 repetições contra o piso A/A; máquina D; rodadas 1–6. ‡ TSBS-DL-1.1, máquina C,
3 rodadas; regret secundário (classes sem censura): 5,68% (natural) e 0,00% (alinhada). § Pareto com 3 objetivos
(leitura, armazenamento e carga calibrada pelo Raw da máquina carregadora: B, C ou D); com 2 objetivos, alinhada S3 = 0,60 / 0,50.

## Table S1 (EN). TSBS design-space evaluation at S0–S3 (Table 6 rows)

| cohort | scale | \|universe\| | \|HBench\| | DSR | regret | Ibest | Ibest (A/A) | Inear (≤ 5%) | rank 1 tied | top-3 | Pareto retention (strict / tolerance) | A/A floor |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| natural | S0 | 24 | 5 | 79.2% | 1.37% | no | yes | yes | yes | yes | 0.00 / 0.00 | 4.6% |
| natural | S1 | 24 | 5 | 79.2% | 1.23% | no | yes | yes | yes | yes | 0.00 / 0.00 | 2.6% |
| natural | S2† | 24 | 5 | 79.2% | 0.74% | no | yes | yes | yes | yes | 0.33 / 0.00 | 1.95% |
| natural | S3‡ | 24 | 5 | 79.2% | 1.16% | no | no | yes | no | no | 0.00 / 0.00§ | 0.34% |
| aligned | S0 | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.57 / 0.67 | 3.6% |
| aligned | S1 | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.60 / 0.50 | 3.6% |
| aligned | S2† | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.67 / 0.50 | 4.59% |
| aligned | S3‡ | 24 | 5 | 79.2% | 0.00% | yes | yes | yes | yes | yes | 0.67 / 0.50§ | 0.16% |

S0/S1: exhaustive Step 7 protocol (machine A). † TSBS-DL-1.2: 60 s logical deadline, CML = mean of min(t, T), tie by the
paired bootstrap over 5 repetitions against the A/A floor; machine D; rounds 1–6. ‡ TSBS-DL-1.1, machine C, 3 rounds;
secondary regret (uncensored classes): 5.68% (natural), 0.00% (aligned). § Three-objective Pareto (read, storage,
load time calibrated by the Raw deployment of the loading machine: B, C or D); two-objective aligned S3 = 0.60 / 0.50.

## Tabela S2 (PT) / Table S2 (EN). Melhor, empate e HBench por escala / Best, tie set and HBench per scale (S2, S3)

| coorte / cohort | escala / scale | melhor / best (CML) | empate com o melhor / tie set | posições de H1…H5 / ranks of H1…H5 |
|---|---|---|---|---|
| natural | S2 (D) | N09 (7,903 s) | as 24 viáveis / all 24 viable | 5, 8, 12, 9, 24 |
| natural | S3 (C) | N06 (18,831 s; QCR 75%) | N06, N08, N12 | 18, 17, 10, 19, 24 |
| alinhada / aligned | S2 (D) | H5 (3,697 s) | H1, H3, H4, H5 | 3, 5, 2, 4, 1 |
| alinhada / aligned | S3 (C) | H5 (9,366 s; QCR 87,5%) | H1, H3, H4, H5 | 3, 5, 2, 4, 1 |

## Tabela S3 (PT) / Table S3 (EN). Crescimento da CML S2→S3, calibrado entre máquinas / Cross-machine calibrated CML growth

| coorte / cohort | r_C/D (piloto S1 / S1 pilot) | S3/S2 calibrado, média geométrica (25 variantes sem B) / calibrated geometric mean (25 variants, B excluded) | faixa / range | natureza / kind |
|---|---:|---:|---|---|
| natural | 0,992 | ≥ 2,39× | 2,34–2,43 | limite inferior / lower bound (25% censurado em S3 / censored at S3) |
| alinhada / aligned | 0,959 | ≥ 2,61× | 2,24–3,03 | limite inferior / lower bound (12,5–25% censurado em S3 / censored at S3) |

Crescimento calibrado = (CML_S3,C / CML_S2,D) / r_C/D, com r_C/D = média geométrica de CML_piloto(C) / CML_piloto(D) nas
8 variantes, por coorte (freeze 1.2). B é censurada nas duas escalas, e a razão dela não é limite.
*Calibrated growth = (CML_S3,C / CML_S2,D) / r_C/D, with r_C/D the per-cohort geometric mean over the 8 variants of
CML_pilot(C) / CML_pilot(D) (freeze 1.2). B is censored at both scales; its ratio is not a bound.*

## Nota padrão / Standard note

- **PT:** "S2 e S3 medidos nos protocolos com deadline limitado (TSBS-DL-1.2, máquina D: D1, D2*, D3, D8, D9, D11, D12,
  D14, D18, D19; TSBS-DL-1.1, máquina C: D1, D2*, D3, D8, D9, D11, D12, D13, D15–D17); não diretamente comparáveis com o
  protocolo exaustivo S0/S1."
- **EN:** "S2 and S3 measured under the bounded-deadline protocols (TSBS-DL-1.2, machine D: D1, D2*, D3, D8, D9, D11, D12,
  D14, D18, D19; TSBS-DL-1.1, machine C: D1, D2*, D3, D8, D9, D11, D12, D13, D15–D17); not directly comparable with the
  exhaustive S0/S1 protocol."
