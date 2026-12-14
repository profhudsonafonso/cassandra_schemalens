# TABLES_FOR_ARTICLE — TPCx S3, universo completo (máquina D, Step 12)

`protocol_version = TPCX-DL-1.1` · `machine_id = D` · `cohort_scope = NA` · `deviation_ids = D1;D2*;D4;D5;D6;D7;D11;D12;D13` · `source_campaign = step12 | step10`

**Nota padrão (PT):** *Medido sob o protocolo de deadline limitado (TPCX-DL-1.1; desvios D1, D2\*, D4–D7, D11–D13; máquina D). O universo é completo: 9 implantações viáveis mais o baseline externo. Quatro variantes foram reusadas do Step 10 (TPCX-DL-1.0, mesma máquina e escala) depois de as âncoras H2 e baseline passarem na regra R7. Não é diretamente comparável com o protocolo exaustivo de S0/S1 do Step 7.*

**Standard note (EN):** *Measured under the bounded-deadline protocol (TPCX-DL-1.1; deviations D1, D2\*, D4–D7, D11–D13; machine D). The universe is complete: 9 viable deployments plus the external baseline. Four variants were reused from Step 10 (TPCX-DL-1.0, same machine and scale) after the H2 and baseline anchors passed rule R7. Not directly comparable with the exhaustive S0/S1 protocol of Step 7.*

## Tabela A — Universo TPCx S3: ranking R4 e empate / R4 ranking and ties

5 repetições × 120 leituras; deadline 10 s; QCR 100 % e TR 0 % em todas as variantes. / 5 repetitions × 120 reads; 10 s deadline; QCR 100 % and TR 0 % for every variant.

| Rank | Variante / Variant | HBench | Fonte / Source | CML ms [IC95 / 95 % CI] | CML / melhor / best [IC95 t] | Empate / Tie | Ingestão / Ingest s | Armaz. / Storage MB |
|---|---|---|---|---|---|---|---|---|
| 1 | h_977291c72920 | | step12 | 68.79 [68.14, 69.49] | 1.000 | best | 600.9 | 230.4 |
| 2 | H2 (h_3f1449e05468) | ✓ | step12 | 68.90 [68.22, 69.56] | 1.002 [0.975, 1.028] | ✓ | 589.6 | 230.4 |
| 3 | h_6745757bf865 | | step12 | 69.41 [68.65, 70.24] | 1.009 [0.989, 1.029] | ✓ | 599.4 | 230.7 |
| 4 | h_6276d5b68197 | | step12 | 69.47 [68.74, 70.06] | 1.010 [0.985, 1.036] | ✓ | 601.0 | 230.7 |
| 5 | h_a9983e2318a9 | | step12 | 69.83 [68.50, 71.17] | 1.015 [0.976, 1.055] | ✓ | 598.3 | 232.6 |
| 6 | h_bdd6bbdce69f | | step10 | 70.39 [69.64, 71.14] | 1.023 [1.004, 1.043] | — | 589.8 | 232.6 |
| 7 | H1 (h_119222012d4e) | ✓ | step10 | 529.48 [527.59, 531.03] | 7.70 [7.58, 7.82] | — | 326.4 | 117.2 |
| 8 | h_aba788b8e7b7 | | step12 | 543.14 [538.74, 547.33] | 7.90 [7.71, 8.08] | — | 330.6 | 117.3 |
| 9 | h_b4bea9150d2e | | step12 | 566.39 [563.90, 569.28] | 8.23 [8.11, 8.36] | — | 328.6 | 119.2 |
| ref. | baseline (b_tpcx_logical_raw) | | step12 | 67.15 [66.61, 67.89] | 0.976 | (fora do universo / outside) | 318.9 | 113.0 |

- **Como o IC do empate é calculado.** IC t 95 % da razão contra o melhor: pareado por repetição na mesma campanha; Welch sobre ln da CML por execução entre campanhas (step10 × step12). / 95 % t CI of the ratio to the best: paired by repetition within a campaign; Welch on ln run-CML across campaigns (step10 × step12).
- **Piso A/A / A/A floor:** 1.85 % (Step 10).
- *Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela B — Métricas globais R9 / R10 (TPCx S3)

| Métrica / Metric | Primária / Primary (âncoras / anchors Step 12) | Sensibilidade / Sensitivity (âncoras / anchors Step 10) |
|---|---|---|
| Melhor / Best | h_977291c72920 | H2 |
| Melhor HBench / Best HBench (rank) | H2 (2) | H2 (1) |
| Regret | 0.16 % (ΔQCR 0 pp) | 0.00 % |
| Ibest estrito / strict | não / no | sim / yes |
| Ibest (A/A) | sim / yes | sim / yes |
| Inear (≤ 5 %) | sim / yes | sim / yes |
| Rank 1 analítico no empate / Analytic rank 1 tied | não / no | não / no |
| Top-3 | sim / yes | sim / yes |
| Pareto estrito / strict (3 obj.) | {H1, H2, h_9772}, retenção / retention 0.67 | {H1, H2, h_bdd6}, 0.67 |
| Pareto com tolerância / tolerance (3 obj.) | {H1, H2, h_6745, h_9772, h_6276, h_a998}, 0.33 | o mesmo / same, 0.33 |
| Pareto estrito / strict (CML + armaz. / storage) | {H1, H2, h_9772}, 0.67 | {H1, H2}, 1.00 |

Tolerâncias / tolerances:
- leitura / read: 1.851 %;
- armazenamento / storage: 2 %;
- escrita / write: 3.22 % (P95 do CV de ingest_seconds / P95 of CV of ingest_seconds).

*Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela C — Âncoras R7 / R7 anchors (S3, máquina D)

| Âncora / Anchor | CML Step 12 | CML Step 10 | Razão / Ratio | Limite / Threshold | Resultado / Result |
|---|---|---|---|---|---|
| H2 | 68.90 | 68.74 | 1.0024 | 3 % | passa / pass |
| baseline | 67.15 | 66.85 | 1.0044 | 3 % | passa / pass |

*Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela D — Manutenção por janela e partição TS3 / Per-window maintenance and TS3 partition (S3)

| Grupo / Group | Variantes / Variants | Janela / Window s | Compactações / Compactions | Flushes | Flush GB | Maior partição / Largest partition | ρ (latência × partição / latency × partition) |
|---|---|---|---|---|---|---|---|
| TS3 3600 s | H2, h_6745, h_bdd6 | 593–603 | 18 | 51 | 4.0 | 322.4 MB | 0.03–0.12 |
| TS3 60 s | h_9772, h_6276, h_a998 | 601–604 | 18 | 51 | 4.0 | 30.1 MB | −0.05–0.01 |
| TS0/TS1 | H1, h_aba7, h_b4be | 330–334 | 6 | 15 | 1.8 | ≤ 0.55 MB | — |
| baseline | b_tpcx_logical_raw | 322 | 6 | 18 | 2.1 | 268.7 MB | 0.05 |

- **Compactação.** Todas as janelas tiveram compactação ativa (D4). / All windows had compaction active (D4).
- **Integridade da medição.** Nenhum swap, OOM ou pausa de GC. / No swap, OOM or GC pauses.

*Nota / Note:* ver nota padrão acima / see standard note above.

## Parágrafo de resultado (PT)

- **Regret.** No universo TPCx completo em S3 (máquina D), o melhor membro de $\mathcal{H}_{bench}$ (H2) fica estatisticamente empatado com a melhor implantação medida (h_977291c72920). O regret é de 0,16 %, abaixo do piso A/A de 1,85 %, e a diferença de QCR é zero.
- **Rank 1 analítico.** O membro de rank analítico 1 (H1) fica 7,7× mais lento em leitura e fora do empate.
- **Pareto.** H1 continua na fronteira de Pareto por ter o menor armazenamento e a ingestão mais rápida do universo.
- **HBench na fronteira.** Os dois membros de $\mathcal{H}_{bench}$ estão no Pareto estrito.

## Result paragraph (EN)

- **Regret.** In the complete TPCx universe at S3 (machine D), the best $\mathcal{H}_{bench}$ member (H2) is statistically tied with the best measured deployment (h_977291c72920). The regret is 0.16 %, below the 1.85 % A/A floor, and the QCR difference is zero.
- **Analytic rank 1.** The analytic rank-1 member (H1) is 7.7× slower on reads and outside the tie set.
- **Pareto.** H1 remains on the Pareto front because it has the smallest storage and the fastest ingestion in the universe.
- **HBench on the front.** Both $\mathcal{H}_{bench}$ members are on the strict Pareto front.
