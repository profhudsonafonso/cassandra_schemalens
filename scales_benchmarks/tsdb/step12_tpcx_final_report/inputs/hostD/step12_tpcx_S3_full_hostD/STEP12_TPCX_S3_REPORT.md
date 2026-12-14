# STEP 12 — TPCx S3, universo completo (máquina D)

`protocol_version = TPCX-DL-1.1` · `machine_id = D` · `cohort_scope = NA` · `deviation_ids = D1;D2*;D4;D5;D6;D7;D11;D12;D13` · `source_campaign`: `step12` (novas + âncoras) e `step10` (reusadas, D13)

## Protocolo e desvios

- **Protocolo.** TPCX-DL-1.1. O freeze foi feito em B em 2026-12-05T15:52Z, com SHA-256 canônico `2c1b35885eb7b9e1fef90104aa1d86eab16bc32edd1c7077e360dd5b28c01b5d`. `freeze_bundle.py verify` deu VERIFY_OK antes de cada etapa. O código foi copiado sem alterações.
- **Desvios em vigor.**
  - D1: deadline lógico de 10 s, com censura.
  - D2*: universo completo, então D2 deixa de valer.
  - D4: compactação e flush registrados.
  - D5: outbox em lotes.
  - D6: semente restaurada de snapshot, com hash.
  - D7: DROP depois da auditoria.
  - D11: S3 medido na máquina D.
  - D12: inferência no nível da repetição.
  - D13: reuso do Step 10 condicionado às âncoras (R7).
- **Detalhes e adaptações.** Estão em `PROTOCOL_DEVIATIONS.md`. As adaptações de ambiente, que não alteram o código congelado, estão em `DECISIONS.json`.
- **Comparabilidade.** As medidas não são diretamente comparáveis com o protocolo exaustivo de S0/S1 do Step 7.
- **Paradas.** Nenhuma parada P1–P4 ocorreu:
  - paridade crítica OK, sem diferença crítica em relação ao Step 10;
  - testes 28/28, integração D6/D7 PASS e corretude 8/8;
  - duração projetada de 6,9 h, contra o teto de 60 h;
  - rotas D→A e D→C OK.

## 1. Execução

| Item | Valor |
|---|---|
| Corretude (smoke congelado, 1 rep, 8 variantes) | 8/8 aprovadas, QCR 100 %, TR 0 % |
| Campanha | 2026-12-05 16:37:14Z → 23:34:30Z (6,95 h) |
| P3 após a rep 1 | rep 1 = 1,30 h; projeção = 6,88 h ≤ 60 h, sem parada |
| Janelas | 40/40 aprovadas (8 variantes × 5 reps), nenhuma descartada, nenhuma interrupção |
| Leituras | 4800/4800 `completed_correct`; nenhum timeout, erro ou resposta incorreta |
| Restauração D6 | `restore_identical_all = True` em todas as execuções |
| Auditoria | PASS em todas (todos os registros, todas as tabelas físicas, paginada) |
| D7 | Removidas só as keyspaces `tpcxdl_06c7_*` desta campanha, depois do hash e da auditoria |
| Atividade externa | Nenhuma no início das etapas (só uma sessão gráfica ociosa de outro usuário) |

## 2. R7: âncoras e reuso

| Âncora | CML Step 12 (ms) | CML Step 10 (ms) | Razão | Desvio | Limite | Resultado | IC95 Welch (ln CML/rep) |
|---|---|---|---|---|---|---|---|
| H2 (h_3f1449e05468) | 68.903 | 68.736 | 1.0024 | 0.24 % | 3 % | **passa** | [0.987, 1.018] |
| baseline (b_tpcx_logical_raw) | 67.147 | 66.849 | 1.0044 | 0.44 % | 3 % | **passa** | [0.983, 1.027] |

As duas âncoras passaram. Por isso, as medições do Step 10 das variantes h_119222012d4e (H1), h_bdd6bbdce69f, h_119222012d4e_aa e b_tpcx_logical_raw_aa foram reusadas sem remedição (`source_campaign = step10`). Os valores primários de H2 e do baseline são os do Step 12; o conjunto com os valores do Step 10 entra como sensibilidade (§4).

## 3. Métricas por variante (S3, 500 estações, 5 reps × 120 leituras, deadline 10 s)

| Variante | Fonte | CML ms [IC95 bootstrap rep] | p95 / p99 capped ms | Ingestão s (ev/s) | Armazenamento vivo (1 nó) | Maior partição (fim) |
|---|---|---|---|---|---|---|
| h_977291c72920 | step12 | 68.79 [68.14, 69.49] | 80.7 / 88.6 | 600.9 (1249) | 230.4 MB | ts3_sensor_60s 30.1 MB |
| H2 h_3f1449e05468 | step12 | 68.90 [68.22, 69.56] | 81.6 / 91.0 | 589.6 (1272) | 230.4 MB | ts3_sensor_3600s 322.4 MB |
| h_6745757bf865 | step12 | 69.41 [68.65, 70.24] | 81.4 / 90.7 | 599.4 (1252) | 230.7 MB | ts3_sensor_3600s 322.4 MB |
| h_6276d5b68197 | step12 | 69.47 [68.74, 70.06] | 81.4 / 88.3 | 601.0 (1248) | 230.7 MB | ts3_sensor_60s 30.1 MB |
| h_a9983e2318a9 | step12 | 69.83 [68.50, 71.17] | 82.6 / 95.3 | 598.3 (1254) | 232.6 MB | ts3_sensor_60s 30.1 MB |
| h_bdd6bbdce69f | step10 | 70.39 [69.64, 71.14] | 82.1 / 95.8 | 589.8 (1272) | 232.6 MB | ts3_sensor_3600s 322.4 MB |
| H1 h_119222012d4e | step10 | 529.48 [527.59, 531.03] | 660.0 / 730.8 | 326.4 (2300) | 117.2 MB | ts0_series_raw 0.5 MB |
| h_aba788b8e7b7 | step12 | 543.14 [538.74, 547.33] | 683.8 / 716.3 | 330.6 (2269) | 117.3 MB | ts1_series_3600s 0.5 MB |
| h_b4bea9150d2e | step12 | 566.39 [563.90, 569.28] | 766.0 / 947.4 | 328.6 (2284) | 119.2 MB | ts1_series_60s 0.06 MB |
| *baseline (ref. externa)* | step12 | 67.15 [66.61, 67.89] | 78.5 / 86.6 | 318.9 (2355) | 113.0 MB | b_tpcx_logical_raw 268.7 MB |
| *H1-AA* | step10 | 525.87 [521.49, 530.48] | 660.8 / 707.7 | 332.3 (2258) | 117.2 MB | — |
| *baseline-AA* | step10 | 67.38 [66.50, 68.30] | 80.2 / 87.1 | 319.4 (2349) | 113.0 MB | — |

- **Censura.** Todas as variantes têm QCR 100 % e TR 0 %, então nenhuma censura foi acionada e nenhum quantil está censurado.
- **Dois regimes.** As implantações formam dois regimes bem separados:
  - as que mantêm a tabela por sensor (TS3) ficam em ≈ 69–70 ms;
  - as três que leem séries por estação (TS0/TS1: H1, h_aba7, h_b4be) ficam em ≈ 530–566 ms, 7,7–8,2× mais lentas.
- **Custo de escrita.** As do primeiro grupo pagam ≈ 1,8× o tempo de ingestão e ≈ 2× o armazenamento.

## 4. Universo completo: R9 (regret sob deadline)

Melhor pela ordem R4 (maior QCR, depois menor CML), sobre as 9 implantações viáveis. $\mathcal{H}_{bench}$ = {h_119222012d4e (rank analítico 1), h_3f1449e05468}.

| Rank R4 | Variante | HBench | CML ms | CML / melhor | IC95 t da razão contra o melhor | Método | Empate |
|---|---|---|---|---|---|---|---|
| 1 | h_977291c72920 | | 68.79 | 1.000 | — | — | melhor |
| 2 | **H2** | ✓ | 68.90 | 1.0016 | [0.975, 1.028] | pareado (n=5) | **sim** |
| 3 | h_6745757bf865 | | 69.41 | 1.0089 | [0.989, 1.029] | pareado | sim |
| 4 | h_6276d5b68197 | | 69.47 | 1.0099 | [0.985, 1.036] | pareado | sim |
| 5 | h_a9983e2318a9 | | 69.83 | 1.0150 | [0.976, 1.055] | pareado | sim |
| 6 | h_bdd6bbdce69f | | 70.39 | 1.0232 | [1.004, 1.043] | Welch (gl 7,97) | não |
| 7 | **H1** | ✓ | 529.48 | 7.697 | [7.578, 7.818] | Welch (gl 4,76) | não |
| 8 | h_aba788b8e7b7 | | 543.14 | 7.895 | [7.711, 8.084] | pareado | não |
| 9 | h_b4bea9150d2e | | 566.39 | 8.233 | [8.113, 8.357] | pareado | não |

| Métrica R9 | Primária (âncoras do Step 12) | Sensibilidade (âncoras do Step 10) |
|---|---|---|
| Melhor do universo | h_977291c72920 (68.79 ms) | H2 (68.74 ms) |
| Melhor membro de HBench | H2 (rank 2) | H2 (rank 1) |
| **Regret** | **0.16 %** (diferença de QCR 0 pp) | 0.00 % |
| Conjunto de empate com o melhor | {h_9772, H2, h_6745, h_6276, h_a998} | {H2, h_9772, h_6745, h_6276, h_a998} |
| Ibest estrito | não | sim |
| Ibest (A/A, empate) | **sim** | sim |
| Inear (≤ 5 %) | **sim** | sim |
| Rank 1 analítico (H1) no empate | **não** | não |
| Top-3 | **sim** | sim |

**Leitura dos resultados:**
- **Melhor em HBench.** O melhor membro de HBench (H2) está estatisticamente empatado com o melhor do universo, e o regret é de 0,16 %, abaixo do piso A/A (1,85 %). Na sensibilidade, H2 é o melhor do universo.
- **Rank 1 analítico.** O membro de rank analítico 1 (H1) fica fora do empate e 7,7× mais lento em leitura no S3. O resultado confirma o que o subconjunto do Step 10 já mostrava.
- **O melhor muda com a âncora.** Ibest estrito depende da âncora, porque a diferença entre h_9772 e H2 (0,16 %) está muito abaixo do ruído. Por isso Ibest (A/A) é a métrica estável.
- **Referência externa.** O baseline fora do universo (b_tpcx_logical_raw, 67,15 ms) ficaria em 1º se fosse incluído (0,976 × o melhor do universo).

## 5. Universo completo: R10 (Pareto empírico)

Objetivos, todos minimizados:
- CML de leitura, agregada;
- armazenamento vivo (tablestats, um nó, média de 5 reps);
- tempo de ingestão (média de 5 reps).

Tolerâncias:
- leitura: piso A/A da célula = 1,851 %;
- armazenamento: 2 %;
- escrita: P95 do CV de ingest_seconds = 3,22 %.

| Conjunto | Primária (âncoras do Step 12) | Retenção HBench | Sensibilidade (âncoras do Step 10) | Retenção |
|---|---|---|---|---|
| Pareto estrito (3 obj.) | {H1, H2, h_9772} | 2/3 = 0,67 | {H1, H2, h_bdd6} | 0,67 |
| Pareto com tolerância (3 obj.) | {H1, H2, h_6745, h_9772, h_6276, h_a998} | 2/6 = 0,33 | o mesmo | 0,33 |
| Pareto estrito (CML + armazenamento) | {H1, H2, h_9772} | 0,67 | {H1, H2} | 1,00 |
| Pareto com tolerância (CML + armazenamento) | {H1, H2, h_6745, h_9772, h_6276, h_a998} | 0,33 | o mesmo | 0,33 |

- **Os dois membros de HBench estão sempre na fronteira.** H1 tem o menor armazenamento e a ingestão mais rápida do universo; H2 tem a ingestão mais rápida do grupo TS3 (589,6 s contra ≈ 600 s), com CML empatada com a do melhor.
- **Retenção com tolerância.** Cai para 1/3 porque as quatro variantes TS3 novas ficam indistinguíveis de H2 dentro das tolerâncias.

## 6. Partições TS3, compactações e ingestão

- **Partições TS3.** As variantes com `ts3_sensor_3600s` (H2, h_6745, h_bdd6) chegam a partições de 322,4 MB, e as com `ts3_sensor_60s` (h_9772, h_6276, h_a998) a 30,1 MB.
  - Em nenhuma das duas famílias a latência cresce com o tamanho estimado da partição no momento da leitura (Spearman ρ entre −0,05 e 0,12; inclinação ≤ 0,01 ms/MB).
  - CML na faixa de 270–325 MB: H2 70,17 ms contra 68,57 abaixo; h_6745 70,01 contra 69,25.
  - A diferença é pequena (≈ 1–2 %) e da ordem do piso A/A. O bucket de 60 s não traz ganho mensurável de leitura no S3.
  - Detalhes em `analysis/tables/T3*_*.csv`.
- **Compactações (D4).** Todas as 40 janelas tiveram compactação ativa, então a sensibilidade "sem compactação" (T4) fica vazia, como no Step 10.
  - Grupo TS3: 18 compactações e 51 flushes por janela, com ≈ 4,0 GB de flush por janela.
  - Grupo TS0/TS1: 6 compactações e 15 flushes, com ≈ 1,8 GB.
  - Nenhum swap, OOM ou pausa de GC registrada. Detalhes em `T2_MAINTENANCE_TELEMETRY.csv`.
- **Ingestão.** O grupo TS3 ingere 750 000 eventos em ≈ 590–601 s (≈ 1250–1272 ev/s); o grupo TS0/TS1 e o baseline levam ≈ 319–331 s (≈ 2270–2355 ev/s).
  - O CV entre repetições vai de 1,0 % a 3,4 %, o que dá eps_write = 3,22 %.
- **Âncoras repetição a repetição.** Estão em `T9b_ANCHOR_REPS.csv`. Os pares A/A do Step 10 diferem 0,68 % (H1) e 0,79 % (baseline), com IC contendo 1 (`T12_AA_PAIRS.csv`).

## 7. Resumos do Step 10 desta máquina (S0, S1, S3; TPCX-DL-1.0; subconjunto D2)

Cópias inalteradas em `step10_summaries/`: relatório, tabelas T1–T8, calibração R5 e ANALYSIS_D4.json.

| Escala | Estações | Ordem R4 (subconjunto de 4) | Piso A/A | Empate com o melhor |
|---|---|---|---|---|
| S0 | 2 | h_bdd6, H2, baseline, H1 | 24.6 % | {baseline, H2, h_bdd6} |
| S1 | 20 | H2, h_bdd6, baseline, H1 | 12.3 % | {baseline, H2, h_bdd6} |
| S3 | 500 | baseline, H2, h_bdd6, H1 | 1.85 % | {baseline} |

Em S3, o Step 12 reproduz o Step 10 nas âncoras (dentro de 0,5 %) e acrescenta as 6 variantes que faltavam no universo.

## 8. Arquivos

- `analysis/analyze_S12.py`, `analysis/ANALYSIS_S12.json` e `analysis/tables/`:
  - T1: métricas por variante;
  - T2: manutenção;
  - T3 e T3s: partições;
  - T4: sensibilidade à compactação;
  - T8: tempos por fase;
  - T9 e T9b: R7;
  - T10 e T10s: R4 e empates;
  - T11 e T11s: Pareto;
  - T12: A/A;
  - T13: resumo R9/R10.
- `runs/S3_correctness/` e `runs/S3_campaign/`: estado, eventos e registros brutos. Os outboxes ficam só na máquina, fora do pacote.
- `PROTOCOL_DEVIATIONS.md`, `TABLES_FOR_ARTICLE.md`, `DECISIONS.json`, `ENV_*`, `HASHES_BEFORE*`.
