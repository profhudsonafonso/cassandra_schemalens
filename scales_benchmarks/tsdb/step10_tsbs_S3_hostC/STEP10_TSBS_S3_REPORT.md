# STEP 10 — TSBS S3 na máquina C (coorte natural) — relatório

Rótulo de todos os números: **TSBS-DL-1.0 · máquina C · desvios D1;D2;D3;D8;D9;D10;D11;D12**. Freeze `PROTOCOL_TSBS_DL_FREEZE.json` sha256 `5c144032308210444c7e21bf00de123b06a32392b869f47ed714293a4eb8a93b`.

## Protocolo e desvios em relação ao Step 7

Esta campanha usa o protocolo TSBS-DL-1.0 (especificação em `SchemaLens_novo_protocolo_TPCx_TSBS.md`), e não o protocolo
exaustivo do Step 7. Em relação ao Step 7:

| ID | Mudança | Benchmark | Natureza | Aplica-se a esta campanha (C, TSBS S3) |
|---|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 30 s, ou 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo | sim, deadline 60 s (R1 atendida em S3) |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global | sim, 8 variantes |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2) | TSBS | escopo | sim, 3 rodadas (R2 não atendida; limitação declarada por A) |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão | não |
| D5 | Outbox gravado em lotes | TPCx | contabilidade do cliente | não |
| D6 | Estado semente restaurado de snapshot | TPCx | preparação | não |
| D7 | Limpeza (DROP) das keyspaces de execuções novas | TPCx | ambiente | não (nenhuma keyspace foi apagada em C) |
| D8 | Oráculo calculado uma vez antes da campanha e conferência de todas as respostas depois da janela | TSBS | momento da validação | sim (oracle10, conferência após cada janela) |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação | sim |
| D10 | TSBS S3 só na coorte natural | TSBS | escopo | sim |
| D11 | S2 e S3 medidos em máquinas diferentes, réplicas com mesmo hardware, imagem e configuração, com calibração em S0/S1 | ambos | ambiente | sim (máquina C; paridade em ENV_PARITY_REPORT.md; calibração R5 em S1) |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise | sim |

Observação sobre o rótulo: o código congelado do pacote (run10.py/analyze10.py) grava `deviation_ids =
D1;D2;D3;D8;D9;D11;D12` nos registros brutos e nas tabelas de análise, sem D10. O código não foi alterado (está congelado,
hash conferido). D10 vale para toda esta campanha (S3 só coorte natural) e foi acrescentado nos relatórios e nas tabelas
deste diretório. Ver `PROTOCOL_DEVIATIONS.md`.

Outras observações de execução (não são desvios de protocolo):
- Uma janela (rep 1, tentativa 1) foi descartada pelo guard de isolamento herdado do Step 7 e repetida, como manda a regra.
  A infraestrutura passou nessa janela (swap 0, sem OOM, sem pausa da JVM > 5 s, 3 nós UN) e não houve linha nova de
  compaction_history nas keyspaces medidas. O código congelado não grava qual amostra reprovou. Os logs dos nós mostram
  compactações de milissegundos só em tabelas de sistema (`system.sstable_activity*`, `system_schema.*`) cerca de 1 h após
  o reinício a frio, dentro dessa janela. As respostas descartadas estão em `runs/S3_C/discarded/` e não entram em nenhuma
  métrica.
- Nenhuma interrupção de processo (não há `INTERRUPTIONS.json` gerado pelo run10; ver `INTERRUPTIONS.json` deste diretório).
- Nenhuma resposta incorreta em nenhuma janela (D8: todas as respostas foram conferidas contra o oráculo após cada janela).

## 1. Execução

- Cluster: 3 nós Cassandra 4.1.12 (imagem `cassandra@sha256:25f6a4d5…`), NTS dc1:3, LOCAL_QUORUM, réplica de A (paridade em
  `ENV_PARITY_REPORT.md`: nenhum item crítico diferente).
- Dados: TSBS cpu-only S3 (40 000 hosts), seed 20261117, extração aninhada do Step 4A; byte a byte idênticos aos de A exceto o
  campo MTIME do cabeçalho gzip (prova em `data/GZIP_MTIME_PROOF_C.json`). 8 keyspaces `v1tsbs_c10b3a_*` carregadas com o
  loader do Step 6 e validadas exaustivamente (contagem + digest multiconjunto), 8/8 PASS (`data/LOAD_S3_C.json`).
- Oráculo S3 em lotes (oracle10), pré-calculado: `oracle_S3/` (2 348 s).
- Medição: `run10.py measure --scale S3 --tag c10b3a --rounds 3 --deadline 60 --reps 5 --cohorts natural`, ordem
  contrabalanceada congelada (semente 20261210), 1 rodada de aquecimento (D9), reinício a frio e flush gate antes
  de cada janela, `INBOX/MEASURING` presente durante cada janela.
- Início 2026-12-04T09:56:37+00:00, fim 2026-12-05T05:12:08+00:00; 5 janelas válidas + 1 descartada; tempo de janelas ≈ 19.1 h
  (projeção pré-campanha: 15.8 h, < 48 h; P3 não acionado).

| rep | tentativa | status | janela (s) | aquecimento (s) | rodadas medidas (s) | drenagem (s) | corretas | timeouts | incorretas | erros |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | DISCARDED_GUARD | 11522.6 | 2925.3 | 8597.1 | 385.1 | 271 | 113 | 0 | 0 |
| 1 | 2 | VALID | 11415.2 | 2901.9 | 8512.9 | 388.2 | 272 | 112 | 0 | 0 |
| 2 | 1 | VALID | 11376.8 | 2888.9 | 8487.6 | 406.1 | 271 | 113 | 0 | 0 |
| 3 | 1 | VALID | 10854.7 | 2680.9 | 8173.6 | 366.3 | 279 | 105 | 0 | 0 |
| 4 | 1 | VALID | 11320.3 | 2866.2 | 8453.9 | 401.2 | 272 | 112 | 0 | 0 |
| 5 | 1 | VALID | 11383.7 | 2879.0 | 8504.5 | 403.3 | 271 | 113 | 0 | 0 |

## 2. Métricas agregadas (pesos uniformes por classe; 16 classes × 3 rodadas × 5 reps = 240 por variante)

| variante | N | QCR (%) | TR (%) | ERR (%) | CML (s) | IC95 CML rep (s) | p50 lim. (s) | p95 lim. (s) | p99 lim. (s) |
|---|---|---|---|---|---|---|---|---|---|
| H1 | 240 | 71.25 | 28.75 | 0.00 | 21.160 | [20.496, 21.824] | 0.037 | 60.000 † | 60.000 † |
| H2 | 240 | 71.25 | 28.75 | 0.00 | 20.986 | [20.426, 21.545] | 0.040 | 60.000 † | 60.000 † |
| H3 | 240 | 71.25 | 28.75 | 0.00 | 21.029 | [20.446, 21.612] | 0.038 | 60.000 † | 60.000 † |
| H4 | 240 | 71.25 | 28.75 | 0.00 | 21.050 | [20.520, 21.579] | 0.039 | 60.000 † | 60.000 † |
| H5 | 240 | 71.25 | 28.75 | 0.00 | 21.260 | [20.888, 21.631] | 0.038 | 60.000 † | 60.000 † |
| Raw | 240 | 71.25 | 28.75 | 0.00 | 21.271 | [20.924, 21.619] | 0.047 | 60.000 † | 60.000 † |
| B | 240 | 70.00 | 30.00 | 0.00 | 21.470 | [21.165, 21.775] | 0.061 | 60.000 † | 60.000 † |
| H1-AA | 240 | 71.25 | 28.75 | 0.00 | 20.979 | [20.506, 21.452] | 0.039 | 60.000 † | 60.000 † |

† percentil censurado: cai no deadline (60 s); é um limite inferior, não uma latência observada (R6).

Ordem R4 (natural): H2 < H3 < H4 < H1 < H5 < Raw < B. Piso A/A (H1 vs H1-AA): 1.90%.

Leitura: em S3, 4 classes de população completa ficam inteiramente censuradas (TR 100%) em todas as variantes
(NQ11, NQ12, NQ14, NQ15) e NQ16 tem TR 60% em todas; NQ10 completa dentro do deadline em todas as variantes
exceto B (TR 20%). Por isso QCR é 71,25% para todas as variantes H e Raw e 70,0% para B; o CML (≈ 21,0–21,5 s) é
dominado pelas classes censuradas, que contribuem 60 s cada. p95 e p99 agregados caem no deadline e são censurados (†).

## 3. Por classe

### 3.1 CML por classe (s; consultas censuradas contam o deadline)

| classe | template | pop. completa | H1 | H2 | H3 | H4 | H5 | Raw | B | H1-AA |
|---|---|---|---|---|---|---|---|---|---|---|
| NQ01 | Q01 | não | 0.001 | 0.001 | 0.001 | 0.001 | 0.001 | 0.001 | 0.004 | 0.001 |
| NQ02 | Q02 | não | 0.012 | 0.001 | 0.001 | 0.011 | 0.001 | 0.014 | 0.006 | 0.002 |
| NQ03 | Q03 | não | 0.005 | 0.014 | 0.016 | 0.005 | 0.005 | 0.022 | 0.004 | 0.005 |
| NQ04 | Q04 | não | 0.003 | 0.013 | 0.003 | 0.003 | 0.003 | 0.003 | 0.032 | 0.015 |
| NQ05 | Q05 | não | 0.005 | 0.005 | 0.005 | 0.004 | 0.004 | 0.015 | 0.017 | 0.005 |
| NQ06 | Q06 | não | 0.021 | 0.033 | 0.019 | 0.033 | 0.030 | 0.021 | 0.025 | 0.034 |
| NQ07 | Q07 | não | 0.010 | 0.024 | 0.009 | 0.010 | 0.010 | 0.024 | 0.015 | 0.014 |
| NQ08 | Q08 | não | 0.090 | 0.080 | 0.082 | 0.077 | 0.067 | 0.076 | 0.069 | 0.066 |
| NQ09 | Q09 | não | 0.523 | 0.586 | 0.531 | 0.565 | 0.561 | 0.611 | 0.768 | 0.508 |
| NQ10 | Q10 | sim | 44.036 | 41.646 | 42.381 | 43.036 | 44.652 | 45.261 | 48.436 | 40.320 |
| NQ11 | Q11 | sim | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 |
| NQ12 | Q12 | sim | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 |
| NQ13 | Q13 | não | 0.007 | 0.008 | 0.009 | 0.005 | 0.003 | 0.016 | 0.056 | 0.008 |
| NQ14 | Q14 | sim | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 |
| NQ15 | Q15 | sim | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 | 60.000 |
| NQ16 | Q16 | sim | 53.842 | 53.361 | 53.404 | 53.049 | 54.816 | 54.280 | 54.086 | 54.687 |

### 3.2 TR por classe (%)

| classe | template | pop. completa | H1 | H2 | H3 | H4 | H5 | Raw | B | H1-AA |
|---|---|---|---|---|---|---|---|---|---|---|
| NQ01 | Q01 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ02 | Q02 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ03 | Q03 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ04 | Q04 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ05 | Q05 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ06 | Q06 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ07 | Q07 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ08 | Q08 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ09 | Q09 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ10 | Q10 | sim | 0 | 0 | 0 | 0 | 0 | 0 | 20 | 0 |
| NQ11 | Q11 | sim | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ12 | Q12 | sim | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ13 | Q13 | não | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ14 | Q14 | sim | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ15 | Q15 | sim | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ16 | Q16 | sim | 60 | 60 | 60 | 60 | 60 | 60 | 60 | 60 |

### 3.3 QCR por classe (%)

| classe | template | pop. completa | H1 | H2 | H3 | H4 | H5 | Raw | B | H1-AA |
|---|---|---|---|---|---|---|---|---|---|---|
| NQ01 | Q01 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ02 | Q02 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ03 | Q03 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ04 | Q04 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ05 | Q05 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ06 | Q06 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ07 | Q07 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ08 | Q08 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ09 | Q09 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ10 | Q10 | sim | 100 | 100 | 100 | 100 | 100 | 100 | 80 | 100 |
| NQ11 | Q11 | sim | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ12 | Q12 | sim | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ13 | Q13 | não | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| NQ14 | Q14 | sim | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ15 | Q15 | sim | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| NQ16 | Q16 | sim | 40 | 40 | 40 | 40 | 40 | 40 | 40 | 40 |

### 3.4 p50/p95/p99 limitados por classe (s; † = censurado, limite inferior)

| classe | template | pop. completa | H1 | H2 | H3 | H4 | H5 | Raw | B | H1-AA |
|---|---|---|---|---|---|---|---|---|---|---|
| NQ01 | Q01 | não | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.05/0.05 | 0.00/0.00/0.00 |
| NQ02 | Q02 | não | 0.00/0.16/0.16 | 0.00/0.00/0.00 | 0.00/0.00/0.00 | 0.00/0.15/0.15 | 0.00/0.00/0.00 | 0.00/0.20/0.20 | 0.00/0.06/0.06 | 0.00/0.00/0.00 |
| NQ03 | Q03 | não | 0.00/0.01/0.01 | 0.00/0.14/0.14 | 0.00/0.18/0.18 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.01/0.14/0.14 | 0.00/0.01/0.01 | 0.00/0.01/0.01 |
| NQ04 | Q04 | não | 0.00/0.01/0.01 | 0.00/0.15/0.15 | 0.00/0.01/0.01 | 0.00/0.00/0.00 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.00/0.26/0.26 | 0.00/0.18/0.18 |
| NQ05 | Q05 | não | 0.01/0.01/0.01 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.00/0.16/0.16 | 0.01/0.16/0.16 | 0.00/0.01/0.01 |
| NQ06 | Q06 | não | 0.02/0.05/0.05 | 0.02/0.18/0.18 | 0.02/0.03/0.03 | 0.02/0.16/0.16 | 0.02/0.16/0.16 | 0.02/0.04/0.04 | 0.02/0.04/0.04 | 0.02/0.21/0.21 |
| NQ07 | Q07 | não | 0.01/0.01/0.01 | 0.01/0.21/0.21 | 0.01/0.01/0.01 | 0.01/0.02/0.02 | 0.01/0.01/0.01 | 0.01/0.22/0.22 | 0.01/0.02/0.02 | 0.01/0.06/0.06 |
| NQ08 | Q08 | não | 0.10/0.24/0.24 | 0.05/0.21/0.21 | 0.10/0.22/0.22 | 0.10/0.10/0.10 | 0.06/0.10/0.10 | 0.05/0.20/0.20 | 0.06/0.10/0.10 | 0.05/0.12/0.12 |
| NQ09 | Q09 | não | 0.58/0.64/0.64 | 0.61/0.74/0.74 | 0.61/0.64/0.64 | 0.61/0.66/0.66 | 0.62/0.72/0.72 | 0.62/0.80/0.80 | 0.85/0.86/0.86 | 0.60/0.68/0.68 |
| NQ10 | Q10 | sim | 46.48/53.36/53.36 | 41.01/56.30/56.30 | 45.97/51.65/51.65 | 45.57/51.20/51.20 | 47.73/51.21/51.21 | 46.94/52.14/52.14 | 47.82/60.00†/60.00† | 43.62/51.44/51.44 |
| NQ11 | Q11 | sim | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† |
| NQ12 | Q12 | sim | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† |
| NQ13 | Q13 | não | 0.01/0.02/0.02 | 0.01/0.02/0.02 | 0.01/0.02/0.02 | 0.00/0.01/0.01 | 0.00/0.01/0.01 | 0.01/0.08/0.08 | 0.01/0.20/0.20 | 0.01/0.02/0.02 |
| NQ14 | Q14 | sim | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† |
| NQ15 | Q15 | sim | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† |
| NQ16 | Q16 | sim | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† | 60.00†/60.00†/60.00† |

### 3.5 Erros por classe (ER/IR/INF, %)

Todas as classes e variantes: ER 0, IR 0, INF 0.

## 4. Comparação com B e com Raw (contrastes no nível da repetição, bootstrap pareado)

| a | b | papel | razão CML a/b | IC95 bootstrap (rep.) | piso A/A (%) | veredito | Δ QCR (p.p.) |
|---|---|---|---|---|---|---|---|
| H1 | B | vs_B | 0.9856 | [0.9704, 1.0005] | 1.90 | TIE | 1.25 |
| H2 | B | vs_B | 0.9774 | [0.9675, 0.9870] | 1.90 | A_FASTER | 1.25 |
| H3 | B | vs_B | 0.9795 | [0.9701, 0.9863] | 1.90 | A_FASTER | 1.25 |
| H4 | B | vs_B | 0.9804 | [0.9720, 0.9878] | 1.90 | A_FASTER | 1.25 |
| H5 | B | vs_B | 0.9902 | [0.9831, 0.9984] | 1.90 | TIE | 1.25 |
| Raw | B | vs_B | 0.9908 | [0.9830, 0.9988] | 1.90 | TIE | 1.25 |
| H1 | Raw | vs_Raw | 0.9947 | [0.9839, 1.0061] | 1.90 | TIE | 0.00 |
| H2 | Raw | vs_Raw | 0.9866 | [0.9779, 0.9924] | 1.90 | TIE | 0.00 |
| H3 | Raw | vs_Raw | 0.9886 | [0.9764, 1.0012] | 1.90 | TIE | 0.00 |
| H4 | Raw | vs_Raw | 0.9896 | [0.9812, 0.9971] | 1.90 | TIE | 0.00 |
| H5 | Raw | vs_Raw | 0.9994 | [0.9917, 1.0081] | 1.90 | TIE | 0.00 |
| H1 | H1-AA | aa_control | 1.0086 | [0.9981, 1.0211] | 1.90 | TIE | — |
| H1 | H2 | vs_best_in_subset | 1.0083 | [1.0000, 1.0180] | 1.90 | TIE | 0.00 |
| H3 | H2 | vs_best_in_subset | 1.0021 | [0.9920, 1.0117] | 1.90 | TIE | 0.00 |
| H4 | H2 | vs_best_in_subset | 1.0031 | [0.9992, 1.0069] | 1.90 | TIE | 0.00 |
| H5 | H2 | vs_best_in_subset | 1.0130 | [1.0035, 1.0231] | 1.90 | TIE | 0.00 |
| Raw | H2 | vs_best_in_subset | 1.0136 | [1.0077, 1.0226] | 1.90 | TIE | 0.00 |
| B | H2 | vs_best_in_subset | 1.0231 | [1.0131, 1.0336] | 1.90 | B_FASTER | -1.25 |

Veredito (refere-se às colunas a e b, não à variante B): A_FASTER = a mais rápida, B_FASTER = b mais rápida; só quando o IC95 exclui 1 **e** a diferença passa do piso A/A; caso contrário TIE. Na linha `B vs H2`, B_FASTER significa que H2 (coluna b) é mais rápida que B.
Contra B, H2, H3 e H4 são mais rápidos (≈ 2%), e H1, H5 e Raw empatam. Contra Raw, todas as variantes H empatam. As diferenças
entre as variantes H e Raw em S3 são ≤ 1,3%, abaixo ou perto do piso A/A, e todas têm a mesma QCR (71,25%); B perde 1,25 p.p.
de QCR por causa de NQ10.

## 5. Métricas relativas ao subconjunto (sem regret global, D2)

- Melhor variante do subconjunto (R4): **H2**; melhor membro HBench: H2.
- Conjunto empatado com a melhor: H1, H2, H3, H4, H5, Raw (B fora do conjunto).
- CML de H1 relativo à melhor do subconjunto: +0.83%.
- Não se calcula regret global: o subconjunto tem 8 variantes de um espaço maior (D2).

## 6. Crescimento S1 → S3 (máquina C; S1 = piloto de calibração em C, coorte natural, 6 rodadas, deadline 60 s)

| variante | CML S1 C (s) | CML S3 C (s) | S3/S1 | QCR S1 → S3 (%) | TR S1 → S3 (%) | CML S1 A (s) |
|---|---|---|---|---|---|---|
| H1 | 0.864 | 21.160 | 24.5× | 100.0 → 71.2 | 0.0 → 28.8 | 0.850 |
| H2 | 0.846 | 20.986 | 24.8× | 100.0 → 71.2 | 0.0 → 28.8 | 0.853 |
| H3 | 0.826 | 21.029 | 25.4× | 100.0 → 71.2 | 0.0 → 28.8 | 0.851 |
| H4 | 0.805 | 21.050 | 26.1× | 100.0 → 71.2 | 0.0 → 28.8 | 0.850 |
| H5 | 0.827 | 21.260 | 25.7× | 100.0 → 71.2 | 0.0 → 28.8 | 0.849 |
| Raw | 0.837 | 21.271 | 25.4× | 100.0 → 71.2 | 0.0 → 28.8 | 0.840 |
| B | 1.654 | 21.470 | 13.0× | 100.0 → 70.0 | 0.0 → 30.0 | 1.556 |
| H1-AA | 0.830 | 20.979 | 25.3× | 100.0 → 71.2 | 0.0 → 28.8 | 0.859 |

Por classe (H1 e B):

| classe | pop. completa | CML S1 H1 (s) | CML S3 H1 (s) | S3/S1 H1 | TR S3 H1 (%) | CML S1 B (s) | CML S3 B (s) | TR S3 B (%) |
|---|---|---|---|---|---|---|---|---|
| NQ01 | não | 0.0006 | 0.0007 | 1.1× | 0 | 0.0007 | 0.0042 | 0 |
| NQ02 | não | 0.0009 | 0.0118 | 12.5× | 0 | 0.0013 | 0.0056 | 0 |
| NQ03 | não | 0.0046 | 0.0045 | 1.0× | 0 | 0.0043 | 0.0044 | 0 |
| NQ04 | não | 0.0028 | 0.0026 | 0.9× | 0 | 0.0031 | 0.0322 | 0 |
| NQ05 | não | 0.0048 | 0.0054 | 1.1× | 0 | 0.0068 | 0.0173 | 0 |
| NQ06 | não | 0.0225 | 0.0211 | 0.9× | 0 | 0.0244 | 0.0247 | 0 |
| NQ07 | não | 0.0080 | 0.0103 | 1.3× | 0 | 0.0111 | 0.0148 | 0 |
| NQ08 | não | 0.0693 | 0.0897 | 1.3× | 0 | 0.0718 | 0.0693 | 0 |
| NQ09 | não | 0.5093 | 0.5234 | 1.0× | 0 | 0.6490 | 0.7682 | 0 |
| NQ10 | sim | 0.4467 | 44.0362 | 98.6× | 0 | 0.5153 | 48.4362 | 20 |
| NQ11 | sim | 2.2271 | 60.0000 | 26.9× | 100 | 2.9261 | 60.0000 | 100 |
| NQ12 | sim | 3.9860 | 60.0000 | 15.1× | 100 | 5.0386 | 60.0000 | 100 |
| NQ13 | não | 0.0084 | 0.0074 | 0.9× | 0 | 0.0121 | 0.0561 | 0 |
| NQ14 | sim | 4.2026 | 60.0000 | 14.3× | 100 | 5.7016 | 60.0000 | 100 |
| NQ15 | sim | 1.7659 | 60.0000 | 34.0× | 100 | 10.7539 | 60.0000 | 100 |
| NQ16 | sim | 0.5620 | 53.8421 | 95.8× | 60 | 0.7448 | 54.0862 | 60 |

Leitura: em S1 nada é censurado e todas as variantes ficam abaixo de 1 s de CML; em S3 (100× mais hosts) o CML sobe ≈ 25×,
puxado pelas classes de população completa, que passam a bater no deadline. As classes que não são de população completa (NQ01–NQ09, NQ13)
permanecem rápidas em S3 (centésimos de segundo; NQ09 ≈ 0,5–0,8 s). A diferença relativa entre as variantes encolhe em S3
porque o deadline iguala as classes censuradas. Os números de S1 vêm do piloto (6 rodadas) e os de S3 de 3 rodadas.

## 7. Armazenamento (S3, após flush; `live_bytes` e `du` das 3 réplicas conforme analyze10/STORAGE.csv)

| variante | tabelas | writes | bytes vivos (S3) | du 3 réplicas (S3) | maior partição (bytes) | bytes vivos S1 | S3/S1 |
|---|---|---|---|---|---|---|---|
| H1 | 3 | 87,840,216 | 3.220 GB | 3.220 GB | 7,007,506 | 30.8 MB | 104.6× |
| H2 | 2 | 87,840,000 | 3.220 GB | 3.220 GB | 5,839,588 | 30.8 MB | 104.7× |
| H3 | 4 | 102,240,216 | 3.843 GB | 3.843 GB | 7,007,506 | 36.6 MB | 105.0× |
| H4 | 4 | 96,480,216 | 4.228 GB | 4.229 GB | 7,007,506 | 40.9 MB | 103.3× |
| H5 | 5 | 110,880,216 | 4.853 GB | 4.853 GB | 7,007,506 | 46.9 MB | 103.6× |
| Raw | 1 | 86,400,000 | 2.966 GB | 2.966 GB | 5,722 | 28.4 MB | 104.3× |
| B | 1 | 86,400,000 | 4.198 GB | 4.199 GB | 3,973 | 41.1 MB | 102.0× |
| H1-AA | 3 | 87,840,216 | 3.220 GB | 3.220 GB | 5,839,588 | 30.8 MB | 104.6× |

## 8. Calibração R5 e comparação com A

Calibração descritiva (R5) em S1, mesmo piloto de A (`calibration_R5/R5_CALIBRATION_C.md`): razão C/A do CML mediana
0.967 (mín 0.924, máx 1.063); Kendall τ da
ordem: natural 0.214, aligned 0.786; critério R1 idêntico em A e C.
Na coorte natural de S1, as variantes H e Raw estão dentro do piso A/A nas duas máquinas, então a ordem entre elas não é
informativa; B é a pior nas duas.

## 9. Limitações

- 3 rodadas por repetição em S3 (D3); A declarou que o critério R2 não foi atendido.
- p95/p99 agregados e de 5 classes estão censurados (limite inferior); nenhuma latência foi estimada ou imputada (R6).
- S3 foi medido só na máquina C; a comparação com A é feita pela calibração R5 em S1, que é descritiva.
- Uma janela descartada pelo guard de isolamento (seção "Protocolo e desvios").

## 10. Arquivos

- `runs/S3_C/RUN.json`, `runs/S3_C/raw_records.csv` (registros brutos, todas as linhas com protocol_version, machine_id,
  cohort_scope, deviation_ids), `runs/S3_C/analysis/*.csv` e `ANALYSIS.json` (analyze10, congelado).
- `TABLES_FOR_ARTICLE.md`, `PROTOCOL_DEVIATIONS.md`, `ENV_PARITY_REPORT.md`, `INTERRUPTIONS.json`.
- `HASHES_BEFORE.sha256`, `HASHES_AFTER.sha256`, `HASHES_DIFF.txt`.
