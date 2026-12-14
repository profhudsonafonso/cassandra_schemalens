# STEP 12 — TSBS S3, universo completo, na máquina C (coortes natural e alinhada): relatório

Rótulo de todos os números: **TSBS-DL-1.1 · máquina C · coortes natural+alinhada · desvios
D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17**. Freeze `PROTOCOL_TSBS_DL_1_1_FREEZE.json` sha256
`303541327f97bf4eba9cbcda3f1cca30c15b22d2dd0c05a1f8336a00ebe80575`. Código de análise `analyze12_C.py` sha256
`2be232488b97ba432fd3f196d85f5bbe4527ef4e7f51b00f15032d9510e1ac8c`.

> **Nota de atualização (2026-12-14):** a primeira versão deste relatório saiu com o Pareto de 3 objetivos PENDENTE,
> porque a máquina B estava desligada. Quando B voltou, o `LOAD_TIMES.json` de B foi copiado para
> `inputs/LOAD_TIMES_B.json` (sha256 `a74091ee…`), e `analyze12_C.py` rodou de novo, sem nenhuma medição nova. Só o R10
> com 3 objetivos mudou; R9, censura, D16 e todas as outras tabelas ficaram idênticas. Ver S12C-PARETO3-RESOLVED.

## Protocolo e desvios

Esta campanha usa o protocolo **TSBS-DL-1.1**: o TSBS-DL-1.0 do Step 10 com as mudanças da Seção 3 do v7.

| ID | Mudança | Aplica-se aqui (C, TSBS S3) |
|---|---|---|
| D1 | Deadline lógico por consulta, com censura e as métricas QCR, TR, CML e quantis limitados | sim, deadline 60 s |
| D2* | Universo completo (26 variantes), em vez do subconjunto do Step 10 | sim, 24 no espaço viável R4, mais B e H1-AA |
| D3 | TSBS S3 com 3 rodadas medidas | sim |
| D8 | Oráculo pré-calculado e conferência das respostas depois da janela | sim, 0 respostas incorretas em todas as janelas |
| D9 | 1 rodada de aquecimento sujeita ao deadline | sim |
| D11 | S2 e S3 em máquinas diferentes, com réplicas de mesmo hardware, imagem e configuração | sim (`ENV_PARITY_REPORT.md`) |
| D12 | Inferência principal no nível da repetição | sim |
| D13 | Reuso das keyspaces do Step 10 (mesma máquina, escala e protocolo) | sim, 8 keyspaces `c10b3a` revalidadas pelo conteúdo |
| D15 | Variantes carregadas em B, C ou D, transferidas como snapshot, importadas e validadas pelo conteúdo | sim, 26/26 PASS |
| D16 | TSBS S3 nas duas coortes (D10 deixa de valer), com comparação natural Step 10 × Step 12 | sim (Seção 6) |
| D17 | Tempo de carga calibrado pelo Raw da mesma máquina carregadora | sim, Raw de B, C e D (Seção 4) |

D4–D7 (só TPCx) não se aplicam. As decisões de execução desta máquina, como swap, reinício, retomada e destino do pacote,
estão em `PROTOCOL_DEVIATIONS.md` e em `BASE/DECISIONS.json` (ids `S12C-*`). Nenhuma delas muda uma regra congelada nem
um dado medido.

## 1. Preparação (C0 e C1)

- **Ambiente:** cluster de 3 nós Cassandra 4.1.12, NTS dc1:3, LOCAL_QUORUM, `--memory 6g`, swap do cgroup igual a 0.
  - Os itens de paridade com A estão em `ENV_FINGERPRINT_C.json` e `ENV_PARITY_REPORT.md`.
  - O `memory.swap.max` voltou a `max` três vezes por ação do systemd. Os detalhes e a correção estão em
    `PROTOCOL_DEVIATIONS.md`, itens S12C-SWAPMAX-FIX, S12C-SNAP-DAEMON-RELOAD e S12C-SYSTEMD-SWAPMAX.
- **26 variantes presentes e validadas** (contagem e digest independente de ordem, contra a referência do Step 6;
  `PRESENT.json`):

  | Origem | Variantes |
  |---|---|
  | Reusadas do Step 10 (D13) | B, Raw, H1, H2, H3, H4, H5, H1-AA |
  | Carregadas em C | N01, N13, N17 |
  | Importadas de D | N03, N04, N06, N08, N10, N12, N15, N18 |
  | Importadas de B | N02, N05, N07, N09, N11, N14, N16 |

- **Oráculo:** o da coorte natural é reusado do Step 10, com hash conferido (`manifests/ORACLE_S3_REUSE.json`). O da
  coorte alinhada foi pré-calculado com memória limitada (`oracle_S3/`).

## 2. Execução (C2)

- **Configuração:** `run12_C.py measure`, um invólucro do runner congelado do Step 10 com estas condições:
  - 26 variantes nas duas coortes;
  - 1 rodada de aquecimento e 3 rodadas medidas;
  - deadline de 60 s;
  - 5 repetições com reinício a frio e ordem contrabalanceada;
  - `INBOX/MEASURING` presente em cada janela.
- **Período:** de 2026-12-06T17:39:30Z a 2026-12-12T19:30:59Z, com cerca de 146 h de calendário.
  - Cada janela válida durou cerca de 16,4 h (59 017–59 284 s).
  - O teto P3 de 192 h não foi atingido.
- **Resultado:** 5 janelas válidas, 3 descartadas pela guarda de isolamento e 2 interrompidas.
  - Todas as janelas terminadas têm **0 respostas incorretas**.
  - Cada janela válida tem 1926 corretas e 570 timeouts.

| rep | tentativa | status | janela (s) | corretas | timeouts | incorretas | guarda | infraestrutura |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 | VALID | 59244.7 | 1926 | 570 | 0 | ok | ok |
| 2 | 1 | INTERRUPTED (reinício da máquina) | — | — | — | — | — | — |
| 2 | 2 | DISCARDED_GUARD (swap) | 59655.9 | 1926 | 570 | 0 | falhou | swap_zero falhou |
| 2 | 3 | INTERRUPTED (ABORT.flag no reinício a frio) | — | — | — | — | — | — |
| 2 | 4 | VALID | 59284.0 | 1926 | 570 | 0 | ok | ok |
| 3 | 1 | DISCARDED_GUARD | 59407.6 | 1925 | 571 | 0 | falhou | ok |
| 3 | 2 | VALID | 59107.3 | 1926 | 570 | 0 | ok | ok |
| 4 | 1 | DISCARDED_GUARD | 59030.7 | 1926 | 570 | 0 | falhou | ok |
| 4 | 2 | VALID | 59023.4 | 1926 | 570 | 0 | ok | ok |
| 5 | 1 | VALID | 59016.6 | 1926 | 570 | 0 | ok | ok |

**Janelas descartadas e interrompidas:**
- Todas foram repetidas, como manda a regra.
- Nenhuma entra em métrica. As respostas descartadas estão em `runs/S3_full/discarded/` (não vão no pacote) e as
  interrupções em `runs/S3_full/INTERRUPTIONS.json`.

**Descartes de rep 3 e rep 4 (tentativa 1):**
- A infraestrutura passou (swap 0, sem OOM, sem pausa da JVM acima de 5 s, 3 nós UN) e não houve linha nova em
  `compaction_history`.
- A guarda congelada não grava qual amostra de `system_views.sstable_tasks` reprovou.
- A partir de 2026-12-11T12:34Z, um coletor somente leitura rodou em paralelo (S12C-SSTABLE-COLLECTOR). Ele cobriu as
  janelas de rep 4 tentativa 2 e rep 5, as duas válidas, com 7 421 amostras por nó e nenhuma amostra não vazia. Os 17 erros
  vieram todos dos reinícios a frio, fora das janelas.
- Por isso a causa dos dois descartes continua não identificada. Esses descartes não afetam as janelas válidas.

## 3. R9: regret sob deadline (universo completo)

O melhor é escolhido pela ordem R4 (maior QCR, depois menor CML) sobre as 24 variantes do espaço viável. O empate usa o
veredito TIE do analisador congelado (bootstrap pareado por repetição, B = 2000). O piso A/A é H1 × H1-AA nesta campanha.

| Coorte | Melhor | Conjunto de empate com o melhor | Melhor membro H | Regret principal | Regret secundário | ΔQCR | Piso A/A | Ibest | Ibest (A/A) | Inear | Rank 1 no empate | Top-3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| natural | N06 (CML 18,831 s, QCR 75%) | N06, N08, N12 | H3 (rank 10) | **1,16%** | 5,68% | 0 pp | 0,34% | não | não | **sim** | não | não |
| alinhada | H5 (CML 9,366 s, QCR 87,5%) | H5, H3, H1, H4 | H5 (rank 1) | **0%** | 0% | 0 pp | 0,16% | **sim** | **sim** | sim | sim | sim |

O regret secundário usa as 12 classes sem censura em nenhuma variante.

**Leitura:**
- **Coorte alinhada.** As consultas são as das hipóteses do HBench, e quatro dos cinco membros de $\mathcal{H}_{bench}$
  (H5, H3, H1, H4) formam o conjunto de empate com o melhor.
  - A melhor variante fora do HBench (N02, rank 6, depois de H2) é 21,6% mais lenta e tem o mesmo QCR.
  - As variantes N com QCR 75% perdem 12,5 pp de QCR por causa da censura em AQ11 e AQ12.
- **Coorte natural.** A diferença entre as variantes é pequena: as 24 viáveis ficam entre 18,83 e 19,15 s (1,7%) e todas
  têm o mesmo QCR (75%).
  - O melhor membro do HBench (H3) fica 1,16% atrás de N06, acima do piso A/A (0,34%), logo não há empate. Isso está
    dentro do Inear (5%).
  - No regret secundário, que usa só as classes sem censura e portanto as consultas rápidas, a diferença sobe para 5,68%.
    Ela vem de classes com CML abaixo de 6 s, em que diferenças absolutas pequenas viram razões maiores.

## 4. R10: Pareto empírico

Os objetivos são estes, com as tolerâncias do Step 8:

| Objetivo | Tolerância |
|---|---|
| CML de leitura por coorte | piso A/A da coorte |
| Armazenamento vivo (`STORAGE_S3.json`) | 2% |
| Tempo de carga calibrado (tempo ÷ tempo do Raw na mesma máquina carregadora) | ε = 4,96%, o P95 da variação pareada |

**Calibração do tempo de carga (D17):**

| Máquina carregadora | Raw de referência | Variantes |
|---|---|---|
| C | 1356,78 s | H1–H5, Raw, B (Step 10); N01, N13, N17 |
| D | 1382,94 s | N03, N04, N06, N08, N10, N12, N15, N18 |
| B | 1332,60 s | N02, N05, N07, N09, N11, N14, N16 |

Os três Raw diferem em menos de 4% entre si, o que mostra que as máquinas carregadoras são comparáveis. A calibração
remove essa diferença. A carga calibrada vai de 1,00 (Raw, N04) a 1,53 (N13, N16).

**Pareto com 3 objetivos (CML, armazenamento, carga calibrada): análise principal de R10.**

| Coorte | Fronteira estrita | H na fronteira estrita | Fronteira ε | H na fronteira ε |
|---|---|---|---|---|
| natural | N04, N06, N09, N10, N17, Raw | nenhum (0%) | N04, N06, N09, Raw | nenhum (0%) |
| alinhada | H1, H2, H3, H5, N04, Raw | H1, H2, H3, H5 (67%) | H1, N04 | H1 (50%) |

**Pareto com 2 objetivos (sensibilidade: CML e armazenamento):**

| Coorte | Fronteira estrita | H na fronteira estrita | Fronteira ε | H na fronteira ε |
|---|---|---|---|---|
| natural | N06, N09, N17, Raw | nenhum (0%) | N04, N06, N09, Raw | nenhum (0%) |
| alinhada | H1, H3, H5, N04, Raw | H1, H3, H5 (60%) | H1, N04 | H1 (50%) |

**Leitura:**
- **Coorte natural.** Nenhum membro do HBench está em nenhuma fronteira, com 2 ou 3 objetivos. O terceiro objetivo
  acrescenta N04 e N10 à fronteira estrita. As fronteiras ε são as mesmas com 2 e 3 objetivos.
- **Coorte alinhada.** O HBench ocupa a maior parte da fronteira estrita: 4 de 6 variantes com 3 objetivos. H2 entra
  pela carga rápida (1,02). Na fronteira ε, H1 divide o espaço com N04, cuja carga e armazenamento são iguais aos do Raw.
- As fronteiras ε não mudam ao acrescentar o tempo de carga.

Os valores por variante estão em `analysis/PARETO_OBJECTIVES.csv`.

## 5. Censura por classe

| Coorte | Classes totalmente censuradas nas 26 variantes | Censura parcial | Sem censura |
|---|---|---|---|
| natural | NQ11, NQ12, NQ14, NQ15 | nenhuma | 12 classes |
| alinhada | AQ14, AQ15 | AQ11, AQ12 (17/26 variantes totalmente censuradas, 9 sem censura) | 12 classes |

**Leitura:**
- Na coorte natural, a censura é igual em todas as variantes, logo não discrimina entre elas. O QCR é 75% em todas as 24
  viáveis e em B.
- Na coorte alinhada, a censura em AQ11 e AQ12 separa dois grupos:
  - QCR 87,5%: H1–H5, N02, N03, N05 e H1-AA;
  - QCR 75%: as demais.
- Detalhe em `analysis/CENSORING_BY_CLASS.csv` e `analysis/CLASS_TABLE.csv`.

## 6. D16: coorte natural, Step 10 × Step 12 (mesma máquina C)

| Variante | CML Step 10 (s) | CML Step 12 (s) | Razão 12/10 | IC95 | QCR 10 → 12 |
|---|---|---|---|---|---|
| H1 | 21,160 | 19,115 | 0,903 | [0,887; 0,922] | 71,25 → 75 |
| H2 | 20,986 | 19,113 | 0,911 | [0,899; 0,928] | 71,25 → 75 |
| H3 | 21,029 | 19,048 | 0,906 | [0,892; 0,924] | 71,25 → 75 |
| H4 | 21,050 | 19,116 | 0,908 | [0,897; 0,925] | 71,25 → 75 |
| H5 | 21,260 | 19,153 | 0,901 | [0,892; 0,912] | 71,25 → 75 |
| Raw | 21,271 | 19,110 | 0,898 | [0,889; 0,908] | 71,25 → 75 |
| B | 21,470 | 20,079 | 0,935 | [0,927; 0,945] | 70 → 75 |
| H1-AA | 20,979 | 19,149 | 0,913 | [0,902; 0,927] | 71,25 → 75 |

**Leitura:**
- Todas as 8 variantes ficaram cerca de 9–10% mais rápidas no Step 12 (veredito A_FASTER contra o piso do Step 10, de
  1,90%), e o QCR subiu para 75% em todas.
- O deslocamento é uniforme: é uma mudança de nível da sessão, com menos censura (QCR de 71,25% para 75%) e CML menor
  em todas as variantes, e não uma mudança de ordem entre elas. A causa não foi isolada. As duas campanhas usam o mesmo
  código congelado, os mesmos dados e as mesmas keyspaces (D13), mas a sessão do Step 12 mede 26 variantes por janela,
  e não 8, e o swap do cgroup foi fixado em 0 pelo systemd (S12C-SYSTEMD-SWAPMAX).
- Ordem R4 no Step 10: H2, H3, H4, H1, H5, Raw, B. No Step 12, no mesmo subconjunto: H3, Raw, H2, H1, H4, H5, B.
  - τ de Kendall = 0,43, e o melhor não é o mesmo.
  - Dentro do subconjunto, as diferenças são menores que os pisos A/A das duas campanhas (0,34% aqui, 1,90% no Step 10).
    Logo a troca de ordem acontece entre variantes praticamente empatadas, e o resultado do Step 10 (sem vencedor claro
    dentro de H no S3 natural) se mantém.

## 7. Arquivos

| Arquivo | Conteúdo |
|---|---|
| `analysis/ANALYSIS.json` | R9, R10, calibração, D16, janelas |
| `analysis/AGGREGATE.csv` | métricas por variante e coorte |
| `analysis/RANKING_R4.csv` | ranking e vereditos contra o melhor |
| `analysis/CONTRASTS.csv` | H contra B, H contra Raw, A/A e todos contra o melhor |
| `analysis/CLASS_TABLE.csv` | métricas por classe |
| `analysis/CENSORING_BY_CLASS.csv` | censura por classe |
| `analysis/PARETO_OBJECTIVES.csv` | objetivos do Pareto por variante |
| `analysis/D16_NATURAL_STEP10_VS_STEP12.csv` | comparação com o Step 10 |
| `analysis/WINDOWS.csv` | janelas de medição |
| `TABLES_FOR_ARTICLE.md` | tabelas com nota em PT e EN |
| `PROTOCOL_DEVIATIONS.md` | desvios e decisões de execução |
| `runs/S3_full/RUN.json`, `raw_records.csv`, `INTERRUPTIONS.json`, `monitor.csv` | registros da execução |

As respostas brutas (`runs/S3_full/responses/`, 17 GB) e as descartadas ficam em C. Os hashes delas estão em
`EXCLUDED_LARGE_FILES.sha256`, dentro do pacote.
