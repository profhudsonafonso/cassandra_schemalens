# Step 12 — TSBS S2, universo completo (máquina D, TSBS-DL-1.2)

**Resumo.** As 26 variantes do universo TSBS (24 viáveis + B + H1-AA) foram medidas em S2 na máquina D, nas coortes
natural e alinhada: 5 janelas válidas de 5, 0 resposta incorreta, 0 janela descartada, cerca de 74 h
(2026-12-10T23:52Z → 2026-12-14T02:01Z; teto P3 de 120 h). Na **coorte alinhada**, o melhor do universo é H5, membro do
HBench: regret 0 %, Ibest sim, e o empate do melhor é {H1, H3, H4, H5}, só membros do HBench. Na **coorte natural**, a
mais plana, as 24 variantes viáveis ficam no empate do melhor: N09 é o melhor pontual, a 0,74 % de H1 (rank 1 do HBench,
5.º no universo). Ibest(A/A), Inear, rank 1 empatado e top-3 valem nas duas coortes. A replicação contra o Step 10 da
máquina A repete a ordem e o empate na coorte alinhada (τ-b 0,905); na natural, a ordem não é estável (τ-b 0,43), como
já se via no Step 10.

Freeze: `PROTOCOL_TSBS_DL_1_2_FREEZE.json` (sha256 `ddccb40a…bc53`, gravado antes de medir). Desvios:
`PROTOCOL_DEVIATIONS.md` (`D1;D2*;D3;D8;D9;D11;D12;D14;D18;D19`). Tabelas: `TABLES_S2.md`. Análise:
`analysis/ANALYSIS.json` e CSVs (código `code/analyze12d.py`, sha256 `a5eee4bd…`).

## 1. Por que D e não A (D19)

A máquina A teve quedas de energia em 2026-12-07 e 2026-12-09, e a campanha S2 do Step 12 nela foi interrompida.
O S2 inteiro foi transferido para D: os insumos foram copiados da A com rsync e verificados por SHA-256 (1.690 arquivos,
nada foi alterado na A), e as 26 variantes foram recarregadas e medidas em D. As medidas S2 da A não entram nas métricas;
o Step 10 S2 da A serve só para a replicação entre máquinas (§6). A parcial da A está arquivada em
`step12_tsbs_S2_full_hostA/` como "interrompido; não usado".

## 2. Calibração entre máquinas (piloto S1, E1)

Piloto S1 em D com o mesmo protocolo dos pilotos de A e C (8 variantes do Step 10, 6 rodadas, 5 repetições, 2 coortes):
5/5 janelas válidas, 0 incorreta (`runs/pilot_S1_D/analysis/MACHINE_RATIOS.json`).

| Razão (média geométrica do CML, 8 variantes) | natural | alinhada | geral |
|---|---:|---:|---:|
| D/C | 1,008 | 1,043 | 1,025 |
| D/A | 0,998 | 0,997 | 0,997 |

O fator r_C/D = 1/1,025 = 0,975 calibra o crescimento S2 (D) → S3 (C) no relatório final do TSBS (freeze 1.2,
`S2_S3_growth`); os valores por coorte também ficam registrados.

## 3. Carga, oráculo e execução

- **Carga:** carregador de memória limitada do Step 6, validação exaustiva contra a referência do Step 6: 26/26 PASS
  (`LOAD_TIMES.json`, de 131,9 s em B a 219,8 s em N13).
- **Oráculo:** `oracle_S2` do Step 10 reaproveitado com hash conferido (96 instâncias, 2 coortes,
  `manifests/ORACLE_S2_REUSE.json`).
- **Campanha:** 1 rodada de aquecimento, rodadas 1–6 com as 26 variantes e rodadas 7–12 só com as 8 do Step 10.
  Ordem contrabalanceada pela semente 20261219. Reinício a frio em cada repetição; conferência D8 depois de cada janela;
  guarda D18 e guardas do Step 7; `INBOX/MEASURING` ativo em cada janela.

| Rep. | Status | Corretas | Incorretas | Timeouts | Janela (s) |
|---:|---|---:|---:|---:|---:|
| 1 | VALID | 6.487 | 0 | 41 | 52.562 |
| 2 | VALID | 6.489 | 0 | 39 | 53.103 |
| 3 | VALID | 6.484 | 0 | 44 | 52.698 |
| 4 | VALID | 6.486 | 0 | 42 | 53.167 |
| 5 | VALID | 6.485 | 0 | 43 | 53.052 |

**Censura:** todos os 209 timeouts são da variante B (fora do espaço viável), nas classes Q12, Q14 e Q15 das duas
coortes. Nenhuma das 24 variantes viáveis teve censura: QCR_u = 100 % em todas, nas duas coortes. Por isso o R4 ordena
só pelo CML.

## 4. Universo completo, rodadas 1–6 (R9)

| | natural | alinhada |
|---|---|---|
| Piso A/A (H1 × H1-AA) | 1,95 % | 4,59 % |
| Melhor (R4) | N09 (7,903 s) | **H5** (3,697 s) |
| Melhor membro do HBench | H1 (7,962 s; 5.º) | H5 (1.º) |
| Regret primário | **0,74 %** (QCR igual) | **0 %** |
| Conjunto de empate do melhor | as 24 viáveis | {H1, H3, H4, H5} |
| Ibest | não | **sim** |
| Ibest (A/A) | sim | sim |
| Inear (5 %) | sim | sim |
| Rank 1 do HBench no empate | sim | sim |
| Top-3 | sim | sim |
| Posição dos membros do HBench (H1…H5) | 5, 8, 12, 9, 24 | 3, 5, 2, 4, 1 |

- **Natural.** Os 24 CML ficam entre 7,90 s e 8,17 s (amplitude de 3,3 %). Todas as razões contra o melhor têm IC95 que
  contém 1 ou ficam abaixo do piso A/A, e a ordem pontual não tem significado estatístico. O regret de 0,74 % fica abaixo
  do piso A/A (1,95 %).
- **Alinhada.** Há estrutura clara: os 5 membros do HBench ocupam as posições 1–5. H2 já fica fora do empate (razão 1,060,
  IC95 [1,046; 1,079]). As 19 coberturas que não estão no HBench ficam entre 1,07× e 2,21× o CML do melhor, e Raw fica
  em 2,16×.
- B (QCR 88,5 % na natural e 90,0 % na alinhada) é dominada por qualquer cobertura viável.

## 5. Pareto (R10)

Objetivos: CML da coorte, armazenamento vivo (soma das 3 réplicas, `STORAGE_S2.json`) e segundos de carga em D.
ε = (piso A/A, 0,02, 0,0496).

| Coorte | Frente estrita (HBench) | Frente ε (HBench) |
|---|---|---|
| natural, 3 objetivos | H1, H2, N04, N09, N17, Raw (H1, H2) | N04, Raw (—) |
| alinhada, 3 objetivos | H1, H2, H3, H5, N04, Raw (H1, H2, H3, H5) | H1, H2, N04, Raw (H1, H2) |

A sensibilidade com 2 objetivos (leitura e armazenamento) dá as mesmas frentes, exceto N17, que sai da frente estrita
natural. Na natural, a frente ε fica só com as variantes mais baratas de guardar e carregar (Raw 292 MB e N04 292 MB,
contra 316 MB de H1 e H2), porque a leitura não separa ninguém dentro do piso.

## 6. Replicação entre máquinas A × D (R7 substituída, 8 variantes)

| | natural | alinhada |
|---|---:|---:|
| Média geométrica do CML D/A | 0,982 | 0,968 |
| τ-b da ordem R4 (7 variantes) | 0,429 | 0,905 |
| Mesmo melhor | não (D: H1; A: H4) | sim (H5) |
| Empate com o melhor | D {H1–H4, Raw} × A {H1–H5, Raw} | idêntico {H1, H3, H4, H5} |

Em S2, D é 2–3 % mais rápida que A (no piloto S1 as duas ficaram iguais, 0,997). Na alinhada, a conclusão se replica por
inteiro. Na natural, as duas máquinas concordam que o subconjunto inteiro está praticamente empatado (só H5 sai do empate
em D), e a ordem pontual não se replica, o que também aparece no R8.

## 7. Validação do número de rodadas (R8, 8 variantes do Step 10, 12 rodadas)

| Coorte | Rodadas | τ-b vs 1–12 | Mesmo empate | Máx. desvio do CML | Piso A/A Step 10 | Rótulo |
|---|---|---:|:-:|---:|---:|---|
| natural | 1–3 | 0,429 | não | 2,41 % | 1,98 % | limitação declarada |
| natural | 1–6 | 0,429 | não | 1,13 % | 1,98 % | limitação declarada |
| alinhada | 1–3 | 0,905 | sim | 1,75 % | 3,56 % | **validado** |
| alinhada | 1–6 | 1,000 | sim | 1,81 % | 3,56 % | **validado** |

Na alinhada, 3 e 6 rodadas reproduzem a conclusão de 12 rodadas: isso valida as 3 rodadas de C em S3 nessa coorte.
Na natural, os CML com 6 rodadas ficam a menos de 1,13 % dos CML com 12, dentro do piso; mas a ordem e o empate mudam
(H5 entra ou sai da borda do empate), porque a coorte é plana. Pela regra, fica como **limitação declarada**, e o rótulo
não muda nenhum resultado.

## 8. Ameaças à validade e sensibilidade

- **Contêineres de outros usuários (main-server-\*).** Estavam ociosos no início da campanha, mas tiveram picos periódicos
  de CPU durante a medição. Os nós do Cassandra têm cpuset próprio e a guarda D18 passou nas 5 janelas. Sensibilidade
  post hoc (descritiva, não congelada): com o descarte dos registros a até ±300 s de uma amostra com > 10 % de CPU (30 %
  dos registros saem):
  - **alinhada:** melhor H3 em vez de H5, empate idêntico {H1, H3, H4, H5}, regret 0 %, τ 0,95 contra a análise
    principal;
  - **natural:** melhor N17, empate com 14 variantes (inclui H1–H4), regret 1,3 %, ainda abaixo do piso (3,3 %);
  - todos os indicadores R9 (Ibest(A/A), Inear, rank 1 empatado, top-3) ficam iguais.
- **swap.max:** voltou a `max` 4 vezes e foi corrigido em ≤ 60 s. O swap usado ficou em 0 byte durante toda a campanha
  (monitor e guarda do Step 7).
- **Coorte natural plana:** a ordem pontual dentro do empate não deve ser interpretada (R8 e A × D).
- **Máquina diferente da do Step 7:** calibrada pelo piloto S1 (D/A 0,997). As conclusões de S2 vêm de uma só campanha
  em D, sem misturar máquinas.

## 9. Arquivos

`LOAD_TIMES.json`, `STORAGE_S2.json`, `runs/S2_full_D/` (RUN.json, raw_records.csv, guard_samples/, monitor),
`analysis/` (AGGREGATE, CLASS_TABLE, CENSORING_BY_CLASS, RANKING_R4, CONTRASTS, PARETO_OBJECTIVES, R8_ROUNDS,
REPLICATION_A_x_D, WINDOWS, ANALYSIS.json), `runs/pilot_S1_D/analysis/MACHINE_RATIOS.*`, `manifests/` (PREFLIGHT,
ORACLE_REUSE, SWAP_PIN, OTHER_CONTAINERS, HASHES_BEFORE), `DECISIONS.json`, `code/`.
