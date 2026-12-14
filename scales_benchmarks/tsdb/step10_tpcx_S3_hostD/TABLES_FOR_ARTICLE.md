# TABLES_FOR_ARTICLE — TPCx S3 (máquina D)

`protocol_version = TPCX-DL-1.0` · `machine_id = D` · `deviation_ids = D1;D2;D4;D5;D6;D7;D11;D12`

**Nota padrão (PT):** *Medido sob o protocolo de deadline limitado (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12; máquina D); não diretamente comparável com o protocolo exaustivo de S0/S1 do Step 7.*

**Standard note (EN):** *Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12; machine D); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela A — TPCx S3: métricas por variante / per-variant metrics

5 repetições × 120 leituras; deadline 10 s; IC95 por bootstrap no nível da repetição (D12). / 5 repetitions × 120 reads; 10 s deadline; repetition-level bootstrap 95 % CI (D12).

| Variante / Variant | QCR % | TR % | CML ms [IC95 / 95 % CI] | p95 capped ms | p99 capped ms | CML / baseline [IC95 pareado / paired 95 % CI] | Ingestão / Ingest ev/s | Rank R4 |
|---|---|---|---|---|---|---|---|---|
| baseline | 100 | 0 | 66.85 [65.99, 67.71] | 78.9 | 86.5 | 1.000 | 2389 | 1 |
| H2 (h_3f1449e05468) | 100 | 0 | 68.74 [68.43, 69.15] | 80.4 | 88.2 | 1.028 [1.015, 1.042] | 1267 | 2 |
| h_bdd6bbdce69f | 100 | 0 | 70.39 [69.64, 71.14] | 82.1 | 95.8 | 1.053 [1.032, 1.078] | 1272 | 3 |
| H1 (h_119222012d4e) | 100 | 0 | 529.48 [527.59, 531.03] | 660.0 | 730.8 | 7.921 [7.813, 8.035] | 2300 | 4 |

Piso A/A / A/A floor: 1.85 %. Conjunto de empate com o melhor / tie set with the best: {baseline}. Ranking dentro do subconjunto de 4 candidatos; não é regret global (D2). / Ranking within a 4-candidate subset; not global regret (D2).
*Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela B — Estabilidade entre escalas / Cross-scale stability (máquina D)

| Escala / Scale | Estações / Stations | Ordem R4 / R4 order | Piso A/A / A/A floor | Empate com o melhor / Tie set | CML H1 / baseline |
|---|---|---|---|---|---|
| S0 | 2 | h_bdd6, H2, baseline, H1 | 24.6 % | {baseline, H2, h_bdd6} | 1.75× |
| S1 | 20 | H2, h_bdd6, baseline, H1 | 12.3 % | {baseline, H2, h_bdd6} | 5.51× |
| S3 | 500 | baseline, H2, h_bdd6, H1 | 1.85 % | {baseline} | 7.92× |

Kendall τ-b: S0→S3 = 0.00; S1→S3 = 0.33. Comparações entre escalas não são pareadas. / Cross-scale comparisons are not paired.
*Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela C — Latência × tamanho de partição TS3 / Latency vs TS3 partition size (S3)

Tamanho estimado no momento da leitura = máx. de partição compactada no fim da execução × (watermark+1)/630. / Size at read estimated as end-of-run compacted max partition × (watermark+1)/630.

| Variante / Variant | Partição máx. / Max partition | Spearman ρ | OLS ms/MB | Leituras em 270–325 MB / Reads in band | CML na faixa / in band | CML abaixo / below |
|---|---|---|---|---|---|---|
| H2 | 322.4 MB | 0.026 | 0.003 | 125 | 69.41 | 68.56 |
| h_bdd6 | 322.4 MB | 0.084 | 0.005 | 125 | 71.09 | 70.21 |
| baseline | 268.7 MB | 0.006 | −0.001 | 0 | — | 66.85 |

*Nota / Note:* ver nota padrão acima / see standard note above.

## Tabela D — Custo de manutenção em S3 / Maintenance cost in S3 (5 janelas / windows)

| Variante / Variant | Janela média s / Mean window s | Compactações / Compactions | Flushes | Bytes de flush / Flush bytes | Swap / OOM / GC pauses |
|---|---|---|---|---|---|
| baseline | 317 | 30 | 90 | 10.6 GB | 0 / 0 / 0 |
| H1 | 330 | 30 | 75 | 9.2 GB | 0 / 0 / 0 |
| H2 | 596 | 90 | 255 | 20.2 GB | 0 / 0 / 0 |
| h_bdd6 | 593 | 90 | 255 | 20.2 GB | 0 / 0 / 0 |

Todas as janelas S3 tiveram compactação ativa (D4). / All S3 windows had compaction active (D4).
*Nota / Note:* ver nota padrão acima / see standard note above.

## Parágrafo de método (PT)

- **Escopo e protocolo.** Em relação ao Step 7, as campanhas S2/S3 usam o protocolo de deadline limitado. Cada consulta tem um deadline lógico (TPCx 10 s; TSBS 30 s, ou 60 s pela regra R1). Timeout é resultado, com censura e com as métricas QCR, TR, CML e quantis limitados (D1). O ranking usa um subconjunto de variantes (TPCx 6, TSBS 8) e não é regret global (D2). O TSBS usa 6 rodadas em S2 e 3 em S3 (D3).
- **Preparação e medição TPCx.** No TPCx:
  - compactação e flush da keyspace medida são permitidos e registrados (D4);
  - o outbox é gravado em lotes, com mutações idênticas (D5);
  - o estado semente é restaurado de um snapshot por variante, com hash registrado (D6);
  - as keyspaces das execuções novas são removidas depois de hash e auditoria (D7).
- **Preparação e escopo TSBS.** No TSBS:
  - o oráculo é calculado uma vez e as respostas são conferidas depois da janela (D8);
  - há 1 rodada de aquecimento, sujeita ao deadline (D9);
  - S3 usa só a coorte natural (D10).
- **Máquinas.** S2 e S3 foram medidos em quatro máquinas réplicas (A, B, C, D). Todas têm o mesmo hardware (i7-13700, 24 CPUs lógicas), a mesma imagem Cassandra 4.1.12 (mesmo digest) e a mesma configuração de cluster (3 nós RF3, cpusets e limites idênticos). A paridade foi verificada e a calibração R5 foi feita em S0/S1 (D11).
- **Inferência.** A inferência principal é feita no nível da repetição (D12).

## Method paragraph (EN)

- **Scope and protocol.** Relative to Step 7, the S2/S3 campaigns use a bounded-deadline protocol. Each query has a logical deadline (TPCx 10 s; TSBS 30 s, or 60 s under rule R1). A timeout is a result, with censoring and the QCR, TR, CML and capped-quantile metrics (D1). The ranking uses a variant subset (TPCx 6, TSBS 8) and is not global regret (D2). TSBS uses 6 rounds in S2 and 3 in S3 (D3).
- **TPCx preparation and measurement.** For TPCx:
  - compaction and flush of the measured keyspace are allowed and logged (D4);
  - the outbox is written in batches, with identical mutations (D5);
  - the seed state is restored from a per-variant snapshot, with the hash recorded (D6);
  - keyspaces of new runs are dropped after hashing and auditing (D7).
- **TSBS preparation and scope.** For TSBS:
  - the oracle is computed once and answers are checked after the window (D8);
  - there is a 1-round warm-up, subject to the deadline (D9);
  - S3 uses only the natural cohort (D10).
- **Machines.** S2 and S3 were measured on four replica machines (A, B, C, D). All have the same hardware (i7-13700, 24 logical CPUs), the same Cassandra 4.1.12 image (same digest) and the same cluster configuration (3-node RF3, identical cpusets and limits). Parity was verified and R5 calibration was done on S0/S1 (D11).
- **Inference.** The primary inference is made at the repetition level (D12).
