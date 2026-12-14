# TABLES_FOR_ARTICLE — TSBS S3 (máquina C, coorte natural)

**Nota (PT):** Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.

**Note (EN):** Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.

Rótulo: TSBS-DL-1.0 · máquina C · desvios D1;D2;D3;D8;D9;D10;D11;D12. Deadline 60 s; 3 rodadas; 5 repetições válidas; 16 classes de consulta; pesos uniformes por classe.

## Tabela 1 — Métricas agregadas por variante (S3, natural)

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

*Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela 2 — Contrastes contra B e Raw (nível da repetição)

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

Veredito refere-se às colunas a/b (A_FASTER = a mais rápida; B_FASTER = b mais rápida). / Verdict refers to columns a/b.

*Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela 3 — TR por classe (%)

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

*Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela 4 — CML por classe (s)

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

*Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela 5 — Crescimento S1 → S3 (máquina C)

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

*S1: piloto de calibração em C (6 rodadas, deadline 60 s, sem censura). Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *S1: calibration pilot on C (6 rounds, 60 s deadline, no censoring). Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Tabela 6 — Armazenamento (S3)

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

*Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); não diretamente comparável com o protocolo exaustivo de S0/S1.* / *Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); not directly comparable with the exhaustive S0/S1 protocol.*

## Parágrafo de método (PT)

As escalas S2 e S3 foram medidas com o protocolo de deadline limitado TSBS-DL-1.0, e não com o protocolo exaustivo de S0/S1.
Cada consulta tem um deadline lógico (D1; 60 s no TSBS, pela regra R1), e as consultas que o ultrapassam são censuradas; as
métricas são a taxa de conclusão correta (QCR), a taxa de timeout (TR), a latência média censurada (CML) e quantis limitados.
Mede-se um subconjunto de 8 variantes, sem regret global (D2), com 3 rodadas em S3 (D3). O oráculo é calculado uma vez antes
da campanha e todas as respostas são conferidas depois de cada janela (D8); há 1 rodada de aquecimento sujeita ao deadline
(D9). Em S3 o TSBS é medido só na coorte natural (D10). As escalas foram medidas em máquinas réplicas com o mesmo hardware,
imagem e configuração, com calibração em S1 (D11). A inferência principal é feita no nível da repetição (D12). D4–D7 se
aplicam só ao TPCx.

## Method paragraph (EN)

Scales S2 and S3 were measured under the bounded-deadline protocol TSBS-DL-1.0 rather than the exhaustive S0/S1 protocol.
Each query has a logical deadline (D1; 60 s for TSBS, by rule R1), and queries that exceed it are censored; the metrics are
the query completion rate (QCR), the timeout rate (TR), the censored mean latency (CML) and capped quantiles. A subset of 8
variants is measured, without global regret (D2), with 3 rounds at S3 (D3). The oracle is computed once before the campaign
and every answer is checked after each window (D8); there is 1 warm-up round subject to the deadline (D9). At S3, TSBS is
measured on the natural cohort only (D10). Scales were measured on replica machines with the same hardware, image and
configuration, calibrated at S1 (D11). The primary inference is at the repetition level (D12). D4–D7 apply only to TPCx.
