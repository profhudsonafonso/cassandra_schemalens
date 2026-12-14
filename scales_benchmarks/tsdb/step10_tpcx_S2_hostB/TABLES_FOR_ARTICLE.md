# TABLES_FOR_ARTICLE — TPCx S0–S2, máquina B (TPCX-DL-1.0)

Todas as tabelas: `protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. 6 variantes (D2), 5 repetições, 120 leituras por execução, deadline lógico de 10 s (D1). Os números vêm de `analysis/*.csv` (gerados por `harness/analysis_b4.py`; este arquivo por `harness/tables_b4.py`).

## Nota padrão das tabelas / Standard table note

- **PT:** Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7.
- **EN:** Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7.

## Parágrafo de método / Method paragraph

**PT.** As escalas S0–S2 do TPCx foram medidas na máquina B, réplica da máquina A (mesmo modelo de CPU, imagem Cassandra 4.1.12 pelo mesmo digest, cpusets, limites de memória e swap, e configuração idêntica byte a byte), com calibração descritiva em S0/S1 contra os resultados originais da máquina A (D11). O protocolo TPCX-DL-1.0 muda o protocolo do Step 7 em: um deadline lógico de 10 s por leitura, cobrindo todo o plano de consulta, com o tempo limitado (censurado) e as métricas QCR, TR, CML e quantis limitados (D1); um subconjunto de 6 variantes, sem regret global (D2); compactação e flush da keyspace medida permitidos e registrados (D4); outbox do cliente gravado em lotes, com mutações idênticas enviadas ao Cassandra (D5); estado semente restaurado por snapshot por variante, com hash conferido (D6); DROP das keyspaces de execuções concluídas, depois do hash e da auditoria (D7); e inferência principal no nível da repetição (D12). D3 e D8–D10 referem-se ao TSBS. O ranking segue R4 (QCR decrescente, depois CML crescente). S3 é medido na máquina D com o mesmo código congelado; o TSBS S2/S3 nas máquinas A e C.

**EN.** TPCx scales S0–S2 were measured on machine B, a replica of machine A (same CPU model, Cassandra 4.1.12 image by the same digest, cpusets, memory and swap limits, byte-identical configuration), with descriptive calibration on S0/S1 against machine A's original results (D11). TPCX-DL-1.0 departs from the Step 7 protocol by: a 10 s logical deadline per read covering the whole query plan, with capped (censored) time and the QCR, TR, CML and capped-quantile metrics (D1); a 6-variant subset without global regret (D2); flush and compaction of the measured keyspace allowed and recorded (D4); a batched client outbox sending identical mutations (D5); seed state restored from a per-variant snapshot with verified hash (D6); DROP of completed run keyspaces after hashing and auditing (D7); and primary inference at the repetition level (D12). D3 and D8–D10 concern TSBS. Ranking follows R4 (QCR descending, then CML ascending). S3 is measured on machine D with the same frozen code; TSBS S2/S3 on machines A and C.

## Tabela 1 — Desempenho de leitura por escala e variante / Read performance by scale and variant

| escala | variante | QCR % | TR % | erro % | incorreta % | CML ms | IC95 rep. CML | p50 lim. | p95 lim. | p99 lim. |
|---|---|---|---|---|---|---|---|---|---|---|
| S0 | H1 | 100.0 | 0.0 | 0.0 | 0.0 | 4.58 | [3.42, 5.74] | 4.02 | 7.81 | 11.71 |
| S0 | H2 | 100.0 | 0.0 | 0.0 | 0.0 | 2.56 | [2.16, 2.96] | 2.23 | 4.74 | 5.73 |
| S0 | h_bdd | 100.0 | 0.0 | 0.0 | 0.0 | 2.57 | [2.17, 2.97] | 2.30 | 4.40 | 5.75 |
| S0 | baseline | 100.0 | 0.0 | 0.0 | 0.0 | 2.95 | [2.46, 3.45] | 2.85 | 4.56 | 7.11 |
| S0 | H1-AA | 100.0 | 0.0 | 0.0 | 0.0 | 4.05 | [3.45, 4.65] | 3.46 | 7.57 | 8.97 |
| S0 | baseline-AA | 100.0 | 0.0 | 0.0 | 0.0 | 2.36 | [2.03, 2.70] | 2.12 | 3.99 | 5.33 |
| S1 | H1 | 100.0 | 0.0 | 0.0 | 0.0 | 34.42 | [30.15, 38.69] | 29.33 | 54.58 | 60.70 |
| S1 | H2 | 100.0 | 0.0 | 0.0 | 0.0 | 7.45 | [6.18, 8.71] | 5.50 | 12.56 | 13.87 |
| S1 | h_bdd | 100.0 | 0.0 | 0.0 | 0.0 | 7.52 | [6.11, 8.92] | 6.11 | 12.39 | 15.57 |
| S1 | baseline | 100.0 | 0.0 | 0.0 | 0.0 | 6.26 | [4.48, 8.04] | 4.85 | 11.07 | 15.60 |
| S1 | H1-AA | 100.0 | 0.0 | 0.0 | 0.0 | 34.32 | [28.31, 40.32] | 27.54 | 54.44 | 60.57 |
| S1 | baseline-AA | 100.0 | 0.0 | 0.0 | 0.0 | 7.56 | [6.41, 8.72] | 6.22 | 11.97 | 12.72 |
| S2 | H1 | 100.0 | 0.0 | 0.0 | 0.0 | 206.01 | [197.62, 214.41] | 199.71 | 266.19 | 319.81 |
| S2 | H2 | 100.0 | 0.0 | 0.0 | 0.0 | 28.52 | [27.67, 29.36] | 26.52 | 38.02 | 51.28 |
| S2 | h_bdd | 100.0 | 0.0 | 0.0 | 0.0 | 27.72 | [26.19, 29.25] | 25.54 | 36.81 | 42.34 |
| S2 | baseline | 100.0 | 0.0 | 0.0 | 0.0 | 26.94 | [25.69, 28.20] | 25.23 | 35.57 | 41.00 |
| S2 | H1-AA | 100.0 | 0.0 | 0.0 | 0.0 | 207.91 | [204.28, 211.54] | 202.27 | 267.04 | 303.40 |
| S2 | baseline-AA | 100.0 | 0.0 | 0.0 | 0.0 | 26.75 | [26.08, 27.42] | 24.79 | 35.50 | 42.74 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. CML = mean of min(t, 10 s) over completed+timeout reads; 95% CI = t interval over the 5 repetition means (df=4). No read reached the deadline; no quantile is censored.</sub>

## Tabela 2 — Ranking R4 e piso A/A / R4 ranking and A/A floor

| escala | ranking R4 (QCR desc, CML asc) | piso A/A % | empatados com o melhor (piso) |
|---|---|---|---|
| S0 | H2 > h_bdd > baseline > H1 | 31.1 | baseline, H2, h_bdd |
| S1 | baseline > H2 > h_bdd > H1 | 25.8 | baseline, H2, h_bdd |
| S2 | baseline > h_bdd > H2 > H1 | 2.4 | baseline |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. A/A floor: 95% quantile of |ln(CML_AA/CML)| in a repetition-stratified read bootstrap (B=2000), max of the two A/A pairs. The repetition-level inference (Table 3) is the primary one (D12).</sub>

## Tabela 3 — Inferência no nível da repetição (D12) / Repetition-level inference

| escala | comparação | razão média de CML | IC95 (t, gl=4) | reps em que a 1ª é mais rápida | p exato (sign-flip) |
|---|---|---|---|---|---|
| S0 | H1 vs baseline | 1.542 | [1.108, 2.145] | 0/5 | 0.0625 |
| S0 | H2 vs baseline | 0.868 | [0.656, 1.148] | 4/5 | 0.3125 |
| S0 | h_bdd vs baseline | 0.873 | [0.728, 1.047] | 4/5 | 0.1250 |
| S0 | H1-AA vs H1 (A/A, same design) | 0.891 | [0.683, 1.163] | 3/5 | 0.3750 |
| S0 | baseline-AA vs baseline (A/A, same design) | 0.801 | [0.688, 0.934] | 5/5 | 0.0625 |
| S1 | H1 vs baseline | 5.600 | [3.893, 8.055] | 0/5 | 0.0625 |
| S1 | H2 vs baseline | 1.206 | [0.836, 1.740] | 1/5 | 0.2500 |
| S1 | h_bdd vs baseline | 1.216 | [0.880, 1.680] | 0/5 | 0.0625 |
| S1 | H1-AA vs H1 (A/A, same design) | 0.993 | [0.862, 1.145] | 3/5 | 0.9375 |
| S1 | baseline-AA vs baseline (A/A, same design) | 1.227 | [0.895, 1.683] | 2/5 | 0.2500 |
| S2 | H1 vs baseline | 7.648 | [7.255, 8.061] | 0/5 | 0.0625 |
| S2 | H2 vs baseline | 1.059 | [0.992, 1.130] | 1/5 | 0.1250 |
| S2 | h_bdd vs baseline | 1.029 | [0.967, 1.095] | 1/5 | 0.3125 |
| S2 | H1-AA vs H1 (A/A, same design) | 1.010 | [0.957, 1.065] | 2/5 | 0.7500 |
| S2 | baseline-AA vs baseline (A/A, same design) | 0.993 | [0.956, 1.032] | 4/5 | 0.7500 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Ratio = exp(mean over repetitions of ln(CML_v/CML_ref)), paired by repetition. With 5 repetitions the smallest attainable two-sided exact p is 0.0625.</sub>

## Tabela 4 — Métricas relativas ao subconjunto (sem regret global) / Subset-relative metrics (no global regret)

| escala | variante | posição R4 | CML / melhor do subconjunto | CML / baseline | média geom. por rep. / melhor da rep. | vezes melhor na rep. | p99 / melhor p99 |
|---|---|---|---|---|---|---|---|
| S0 | H1 | 4 | 1.792 | 1.553 | 1.887 | 0/5 | 2.043 |
| S0 | H2 | 1 | 1.000 | 0.867 | 1.063 | 3/5 | 1.000 |
| S0 | h_bdd | 2 | 1.006 | 0.872 | 1.069 | 2/5 | 1.003 |
| S0 | baseline | 3 | 1.154 | 1.000 | 1.224 | 0/5 | 1.241 |
| S1 | H1 | 4 | 5.499 | 5.499 | 5.750 | 0/5 | 4.375 |
| S1 | H2 | 2 | 1.190 | 1.190 | 1.239 | 1/5 | 1.000 |
| S1 | h_bdd | 3 | 1.201 | 1.201 | 1.249 | 0/5 | 1.122 |
| S1 | baseline | 1 | 1.000 | 1.000 | 1.027 | 4/5 | 1.124 |
| S2 | H1 | 4 | 7.646 | 7.646 | 7.727 | 0/5 | 7.800 |
| S2 | H2 | 3 | 1.058 | 1.058 | 1.070 | 0/5 | 1.251 |
| S2 | h_bdd | 2 | 1.029 | 1.029 | 1.039 | 1/5 | 1.033 |
| S2 | baseline | 1 | 1.000 | 1.000 | 1.010 | 4/5 | 1.000 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Subset = the 4 ranked candidates (H1, H2, h_bdd, baseline); A/A replicas are excluded. These ratios are relative to this subset only and are not regret against the full design space.</sub>

## Tabela 5 — Ingestão e armazenamento / Ingestion and storage

| escala | variante | ingestão ev/s | dp | armazenamento vivo MB (por nó) | tabelas | maior partição MB | requisições CQL por leitura |
|---|---|---|---|---|---|---|---|
| S0 | H1 | 1282 | 205 | 0.50 | ts0_series_raw | 0.55 | 4 |
| S0 | H2 | 948 | 147 | 1.03 | ts0_series_raw, ts3_sensor_3600s | 1.13 | 2 |
| S0 | h_bdd | 932 | 118 | 1.04 | ts1_series_60s, ts3_sensor_3600s | 1.13 | 2 |
| S0 | baseline | 1228 | 132 | 0.54 | b_tpcx_logical_raw | 1.13 | 2 |
| S0 | H1-AA | 1390 | 109 | 0.50 | ts0_series_raw | 0.55 | 4 |
| S0 | baseline-AA | 1483 | 143 | 0.54 | b_tpcx_logical_raw | 1.13 | 2 |
| S1 | H1 | 2193 | 184 | 4.68 | ts0_series_raw | 0.55 | 40 |
| S1 | H2 | 1222 | 122 | 9.45 | ts0_series_raw, ts3_sensor_3600s | 10.09 | 2 |
| S1 | h_bdd | 1216 | 159 | 9.52 | ts1_series_60s, ts3_sensor_3600s | 10.09 | 2 |
| S1 | baseline | 2408 | 383 | 4.72 | b_tpcx_logical_raw | 10.09 | 2 |
| S1 | H1-AA | 2266 | 241 | 4.69 | ts0_series_raw | 0.55 | 40 |
| S1 | baseline-AA | 2145 | 170 | 4.72 | b_tpcx_logical_raw | 10.09 | 2 |
| S2 | H1 | 2458 | 51 | 46.81 | ts0_series_raw | 0.65 | 400 |
| S2 | H2 | 1317 | 80 | 92.47 | ts0_series_raw, ts3_sensor_3600s | 74.98 | 2 |
| S2 | h_bdd | 1330 | 42 | 93.29 | ts1_series_60s, ts3_sensor_3600s | 74.98 | 2 |
| S2 | baseline | 2600 | 106 | 45.46 | b_tpcx_logical_raw | 129.56 | 2 |
| S2 | H1-AA | 2509 | 72 | 46.81 | ts0_series_raw | 0.65 | 400 |
| S2 | baseline-AA | 2534 | 129 | 45.46 | b_tpcx_logical_raw | 129.56 | 2 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Ingestion with the batched outbox (D5) is not comparable with Step 7 ingestion figures. Storage = nodetool tablestats space used (live) of the measured keyspace, one node.</sub>

## Tabela 6 — Latência em função do tamanho da partição TS3 / Latency vs TS3 partition size (S0 → S1 → S2)

| variante | maior partição TS3/lógica MB | CML ms | p99 lim. ms | inclinação log-log CML | inclinação log-log p99 |
|---|---|---|---|---|---|
| H2 | 1.13 → 10.09 → 74.98 | 2.56 → 7.45 → 28.52 | 5.73 → 13.87 → 51.28 | 0.57 | 0.52 |
| h_bdd | 1.13 → 10.09 → 74.98 | 2.57 → 7.52 → 27.72 | 5.75 → 15.57 → 42.34 | 0.57 | 0.48 |
| baseline | 1.13 → 10.09 → 129.56 | 2.95 → 6.26 → 26.94 | 7.11 → 15.60 → 41.00 | 0.47 | 0.37 |
| baseline-AA | 1.13 → 10.09 → 129.56 | 2.36 → 7.56 → 26.75 | 5.33 → 12.72 → 42.74 | 0.51 | 0.44 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Descriptive, 3 points per variant; partition size co-varies with the number of stations, so the slope is not a causal effect of partition size. H1 (ts0 partitions ≈0.55–0.65 MB) is the control: its latency follows the number of CQL requests per read (4 → 40 → 400).</sub>

## Tabela 7 — Telemetria de manutenção por janela (média das 5 repetições) / Maintenance telemetry per window

| escala | variante | compactações | flushes | compactação MB in | flush MB | CPU s (3 nós) | memória pico GB | pausas GC | swap | janela s |
|---|---|---|---|---|---|---|---|---|---|---|
| S0 | H1 | 0.0 | 0.0 | 0.0 | 0 | 15 | 2.59 | 0 | 0 | 4 |
| S0 | H2 | 0.0 | 0.0 | 0.0 | 0 | 18 | 2.59 | 0 | 0 | 5 |
| S0 | h_bdd | 0.0 | 0.0 | 0.0 | 0 | 17 | 2.59 | 0 | 0 | 5 |
| S0 | baseline | 0.0 | 0.0 | 0.0 | 0 | 15 | 2.58 | 0 | 0 | 4 |
| S0 | H1-AA | 0.0 | 0.0 | 0.0 | 0 | 15 | 2.60 | 0 | 0 | 4 |
| S0 | baseline-AA | 0.0 | 0.0 | 0.0 | 0 | 14 | 2.60 | 0 | 0 | 4 |
| S1 | H1 | 0.0 | 0.0 | 0.0 | 0 | 32 | 2.63 | 0 | 0 | 16 |
| S1 | H2 | 0.0 | 0.0 | 0.0 | 0 | 49 | 2.63 | 0 | 0 | 27 |
| S1 | h_bdd | 0.0 | 0.0 | 0.0 | 0 | 49 | 2.64 | 0 | 0 | 27 |
| S1 | baseline | 0.0 | 0.0 | 0.0 | 0 | 30 | 2.62 | 0 | 0 | 15 |
| S1 | H1-AA | 0.0 | 0.0 | 0.0 | 0 | 29 | 2.63 | 0 | 0 | 15 |
| S1 | baseline-AA | 0.0 | 0.0 | 0.0 | 0 | 27 | 2.62 | 0 | 0 | 17 |
| S2 | H1 | 0.0 | 6.0 | 0.0 | 736 | 174 | 2.87 | 0 | 0 | 124 |
| S2 | H2 | 6.0 | 18.0 | 67.1 | 1406 | 338 | 3.10 | 0 | 0 | 230 |
| S2 | h_bdd | 6.0 | 18.0 | 67.9 | 1405 | 332 | 3.08 | 0 | 0 | 228 |
| S2 | baseline | 0.0 | 6.0 | 0.0 | 709 | 153 | 2.85 | 0 | 0 | 118 |
| S2 | H1-AA | 0.0 | 6.0 | 0.0 | 737 | 164 | 2.86 | 0 | 0 | 122 |
| S2 | baseline-AA | 0.0 | 6.0 | 0.0 | 709 | 148 | 2.83 | 0 | 0 | 121 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Counts summed over the 3 nodes, measured keyspace only (D4). No window was discarded; no other-keyspace compaction, swap, OOM, JVM pause > 5 s or non-UN node was observed.</sub>

## Tabela 8 — Sensibilidade a janelas com compactação / Sensitivity to windows with compaction

| escala | janelas com compactação | por variante | ranking (todas) | ranking (sem compactação) |
|---|---|---|---|---|
| S0 | 0/30 | {"H1": 0, "H2": 0, "h_bdd": 0, "baseline": 0, "H1-AA": 0, "baseline-AA": 0} | H2 > h_bdd > baseline > H1 | H2 > h_bdd > baseline > H1 |
| S1 | 0/30 | {"H1": 0, "H2": 0, "h_bdd": 0, "baseline": 0, "H1-AA": 0, "baseline-AA": 0} | baseline > H2 > h_bdd > H1 | baseline > H2 > h_bdd > H1 |
| S2 | 10/30 | {"H1": 0, "H2": 5, "h_bdd": 5, "baseline": 0, "H1-AA": 0, "baseline-AA": 0} | baseline > h_bdd > H2 > H1 | not identifiable (some candidate has no compaction-free window) |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. In S2 compaction occurred in every window of the two dual-table designs (H2, h_bdd: 600 000 physical inserts vs 300 000) and in no other window: compaction is a property of the design, so a compaction-free ranking is not identifiable for them.</sub>

## Tabela 9 — Diagnóstico do piso A/A: efeito da posição na ordem / A/A floor diagnosis: order-position effect

| escala | posição após o reinício a frio | CML / média da variante | IC95 |
|---|---|---|---|
| S0 | 1 | 1.204 | [1.101, 1.316] |
| S0 | 2 | 1.068 | [1.018, 1.122] |
| S0 | 3 | 0.938 | [0.849, 1.036] |
| S0 | 4 | 0.942 | [0.882, 1.006] |
| S0 | 5 | 0.915 | [0.788, 1.063] |
| S0 | 6 | 0.919 | [0.841, 1.003] |
| S1 | 1 | 0.992 | [0.905, 1.088] |
| S1 | 2 | 1.023 | [0.891, 1.176] |
| S1 | 3 | 1.018 | [0.897, 1.156] |
| S1 | 4 | 1.029 | [0.815, 1.300] |
| S1 | 5 | 0.952 | [0.843, 1.073] |
| S1 | 6 | 0.933 | [0.684, 1.272] |
| S2 | 1 | 1.038 | [1.014, 1.063] |
| S2 | 2 | 1.008 | [0.989, 1.028] |
| S2 | 3 | 0.993 | [0.965, 1.023] |
| S2 | 4 | 0.993 | [0.954, 1.033] |
| S2 | 5 | 0.989 | [0.976, 1.003] |
| S2 | 6 | 0.977 | [0.949, 1.005] |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Position 1 = first run after the per-repetition cold restart of the 3 nodes.</sub>

## Tabela 10 — Variabilidade entre execuções, A × B / Run-to-run variability, A vs B (S0/S1)

| escala | variante | CV entre reps A % (Step 7, média) | CV entre reps B % (CML) |
|---|---|---|---|
| S0 | H1 | 16.1 | 20.4 |
| S0 | H2 | 13.2 | 12.5 |
| S0 | h_bdd | 5.0 | 12.5 |
| S0 | baseline | 20.9 | 13.5 |
| S0 | H1-AA | 3.2 | 12.0 |
| S0 | baseline-AA | 11.0 | 11.4 |
| S1 | H1 | 5.5 | 10.0 |
| S1 | H2 | 4.0 | 13.7 |
| S1 | h_bdd | 6.6 | 15.1 |
| S1 | baseline | 4.5 | 22.9 |
| S1 | H1-AA | 3.4 | 14.1 |
| S1 | baseline-AA | 4.0 | 12.3 |

<sub>`protocol_version=TPCX-DL-1.0` · `machine_id=B` · `deviation_ids=D1;D2;D4;D5;D6;D7;D11;D12`. EN: Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; D3, D8–D10 do not apply to TPCx); machine B (replica of machine A); not directly comparable with the exhaustive S0/S1 protocol of Step 7. PT: Medido sob o protocolo com deadline (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; D3 e D8–D10 não se aplicam ao TPCx); máquina B (réplica da máquina A); não diretamente comparável com o protocolo exaustivo S0/S1 do Step 7. Machine A: Step 7 frozen protocol (mean latency per run); machine B: TPCX-DL-1.0 (CML per run). Descriptive only.</sub>
