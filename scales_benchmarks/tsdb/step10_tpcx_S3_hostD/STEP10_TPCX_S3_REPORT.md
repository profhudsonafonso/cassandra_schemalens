# STEP10 — TPCx S3 na máquina D

`protocol_version = TPCX-DL-1.0` · `machine_id = D` · `deviation_ids = D1;D2;D4;D5;D6;D7;D11;D12` · freeze `3fcbc922…7d19`
Repositório: `experiment/scales-tsdb-stepwise` @ `c6a2c32` (clonado; sem commit nem push). Data: 2026-12-04.

## Protocolo e desvios em relação ao Step 7

| ID | Mudança | Benchmark | Natureza | Nesta campanha |
|---|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo | aplicado; nenhum timeout em S3 |
| D2 | Subconjunto de variantes: TPCx 6 | ambos | escopo; sem regret global | aplicado |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 | TSBS | escopo | não se aplica |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão | aplicado; 30/30 janelas S3 com compactação |
| D5 | Outbox gravado em lotes (mutações idênticas) | TPCx | contabilidade do cliente | aplicado |
| D6 | Estado semente restaurado de snapshot por variante (hash registrado) | TPCx | preparação | aplicado; restauração idêntica em 100 % |
| D7 | DROP das keyspaces de execuções novas concluídas, após hash e auditoria | TPCx | ambiente | aplicado |
| D8 | Oráculo TSBS calculado uma vez | TSBS | validação | não se aplica |
| D9 | Aquecimento TSBS de 1 rodada | TSBS | preparação | não se aplica |
| D10 | TSBS S3 só coorte natural | TSBS | escopo | não se aplica |
| D11 | S2/S3 em máquinas diferentes (réplicas), calibração em S0/S1 | ambos | ambiente | aplicado (máquina D) |
| D12 | Inferência principal no nível da repetição | ambos | análise | aplicado |

Detalhes e adaptações de ambiente (que não alteram o protocolo): `PROTOCOL_DEVIATIONS.md`. Paridade: `ENV_PARITY_REPORT.md`. Decisões: `DECISIONS.json`.
**Todos os números abaixo são TPCX-DL-1.0, máquina D, e não são diretamente comparáveis com o protocolo exaustivo S0/S1 do Step 7.**

## 1. Resumo

- **Execução completa, sem paradas.** S3: corretude 6/6 e campanha 30/30 execuções aprovadas (5 repetições × 6 variantes). Nenhuma tentativa descartada e nenhuma interrupção. Campanha de 08:36 a 13:04 UTC (4,46 h).
- **3600/3600 leituras medidas corretas** (QCR = 100 %, TR = 0 %, sem erros, respostas incorretas ou falhas de infraestrutura). As auditorias de todas as tabelas físicas passaram em todas as execuções.
- **Ranking R4 em S3:** baseline < H2 < h_bdd6 < H1 (CML 66,8 / 68,7 / 70,4 / 529,5 ms).
- **Piso A/A em S3 de 1,85 %**, muito mais estreito que em S0 (24,6 %) e S1 (12,3 %). Com isso, o empate S0/S1 {baseline, H2, h_bdd6} **se desfaz em S3**:
  - H2 fica +2,8 % sobre o baseline (IC95 pareado 1,015–1,042);
  - h_bdd6 fica +5,3 % (IC95 1,032–1,078).
  São diferenças pequenas, mas acima do piso. H1 continua o pior, agora 7,9× o baseline.
- **Partições TS3 de ~270–322 MB:** nenhuma relação mensurável entre o tamanho estimado da partição e a latência de leitura.
  - Spearman ρ = 0,03 (H2) e 0,08 (h_bdd6).
  - Inclinação OLS de cerca de 0,003–0,005 ms/MB.
  - Na faixa de 270–325 MB, a CML foi de 69,4 ms (H2) e 71,1 ms (h_bdd6), contra 68,6 e 70,2 ms abaixo da faixa.
  - Isso responde à lacuna do Step 7 §14, com a ressalva de que o tamanho é estimado (§5).
- **Custo das variantes TS3 está na escrita, não na leitura.** H2 e h_bdd6 fazem escrita dupla e, em comparação com o baseline:
  - ingerem cerca de 47 % menos (≈1270 contra ≈2390 ev/s);
  - têm janelas cerca de 1,9× mais longas;
  - fazem 3× mais compactações (90 contra 30 por 5 janelas) e o dobro de bytes de flush.

## 2. Execução

| Etapa | Início (UTC) | Fim (UTC) | Execuções | Aprovadas | Descartadas | Interrupções |
|---|---|---|---|---|---|---|
| S0 corretude / campanha | 06:09 | 06:51 | 6 / 30 | 6 / 30 | 0 | 0 |
| S1 corretude / campanha | 07:11 | 08:13 | 6 / 30 | 6 / 30 | 0 | 0 |
| S3 corretude | 08:14 | 08:36 | 6 | 6 | 0 | 0 |
| S3 campanha | 08:36 | 13:04 | 30 | 30 | 0 | 0 |

- **Reinícios:** um reinício planejado do cluster por repetição (≈93 s cada), conforme o freeze.
- **Ordem:** contrabalanceada entre repetições (`CAMPAIGN_STATE.json/orders`).
- **Interrupções:** detalhes em `INTERRUPTIONS.json` (vazio).
- **Duração:** a projeção do `project()` congelado era 2,02 h. A duração real foi 4,46 h, porque as janelas das variantes TS3 em S3 (≈595 s) cresceram mais do que a extrapolação linear de S0/S1 (D3-2). Isso fica muito abaixo do teto P3 de 120 h.

Atividade externa: verificada antes de cada etapa. Nenhuma atividade de outros usuários (kretzer, pedro) durante as medições; só uma sessão gráfica ociosa de `kretzer.enzo` e um contêiner Postgres ocioso de outro usuário.

## 3. Métricas por variante — S3 (T1, T5)

TPCX-DL-1.0, máquina D, 5 repetições × 120 leituras, deadline 10 s.

| Variante | QCR % | TR % | CML ms (IC95 rep.) | p50 / p95 / p99 capped ms | Razão vs baseline (IC95 pareado) | Ingestão ev/s |
|---|---|---|---|---|---|---|
| baseline | 100 | 0 | 66,85 (65,99–67,71) | 66,5 / 78,9 / 86,5 | 1,000 | 2389 |
| baseline-AA | 100 | 0 | 67,38 (66,50–68,30) | 66,7 / 80,2 / 87,1 | — | 2349 |
| H2 (h_3f14) | 100 | 0 | 68,74 (68,43–69,15) | 68,0 / 80,4 / 88,2 | 1,028 (1,015–1,042) | 1267 |
| h_bdd6 (vencedora S1 Step 7) | 100 | 0 | 70,39 (69,64–71,14) | 69,3 / 82,1 / 95,8 | 1,053 (1,032–1,078) | 1272 |
| H1 (h_1192) | 100 | 0 | 529,48 (527,59–531,03) | 517,2 / 660,0 / 730,8 | 7,921 (7,813–8,035) | 2300 |
| H1-AA | 100 | 0 | 525,87 (521,49–530,48) | 515,7 / 660,8 / 707,7 | — | 2257 |

Nenhum quantil está censurado. O ranking é apenas dentro do subconjunto de 4 candidatos e não é regret global (D2).

## 4. Estabilidade entre escalas (T5, T6)

| Escala | Ordem R4 | Piso A/A | Conjunto de empate com o melhor |
|---|---|---|---|
| S0 | h_bdd6, H2, baseline, H1 | 24,6 % | {baseline, H2, h_bdd6} |
| S1 | H2, h_bdd6, baseline, H1 | 12,3 % | {baseline, H2, h_bdd6} |
| S3 | baseline, H2, h_bdd6, H1 | 1,85 % | {baseline} |

- **Ordem R4:** a ordem estrita dentro do empate de S0/S1 é ruído. Kendall τ-b S0→S3 = 0,00 e S1→S3 = 0,33.
- **Constantes entre escalas:**
  - H1 é sempre o pior, e a distância cresce: 1,75× em S0, 5,5× em S1 e 7,9× em S3;
  - as três variantes restantes ficam a menos de 6 % uma da outra.
- **Crescimento da CML de S1 para S3 (25× mais estações):**
  - baseline 9,5×;
  - H2 10,4×;
  - h_bdd6 10,3×;
  - H1 13,6×.

## 5. Latência × partições TS3 de ~270–320 MB (T3, T3s)

- **Base da estimativa.**
  - O tamanho de partição no momento de cada leitura é **estimado**: `compacted_partition_max_bytes` medido no fim da execução × (watermark_step+1)/630. O crescimento é linear e determinístico no workload.
  - O valor de fim de execução bate exatamente com o Step 6:
    - TS3 `ts3_sensor_3600s`: 322,38 MB;
    - baseline: 268,65 MB;
    - H1 `ts0_series_raw`: 0,55 MB.

| Variante | Partição máx. (fim) | ρ Spearman lat × partição | Inclinação OLS ms/MB | Leituras na faixa 270–325 MB | CML na faixa | CML abaixo |
|---|---|---|---|---|---|---|
| H2 | 322,4 MB | 0,026 | 0,003 | 125 | 69,41 ms | 68,56 ms |
| h_bdd6 | 322,4 MB | 0,084 | 0,005 | 125 | 71,09 ms | 70,21 ms |
| baseline | 268,7 MB | 0,006 | −0,001 | 0 (máx. 268,7) | — | 66,85 ms |
| H1 | 0,55 MB | −0,003 | (n. s.) | 0 | — | 529,48 ms |

- **Por quintil de tamanho (T3):**
  - H2 vai de 68,4 ms (69–119 MB) a 69,4 ms (272–322 MB);
  - h_bdd6 vai de 69,7 a 71,1 ms;
  - o baseline fica plano em 66,5–67,3 ms entre 57 e 269 MB;
  - o p95 capped não cresce com o tamanho.
- **Leitura:**
  - nesse workload (leituras por intervalo dentro da partição, deadline 10 s), partições de até ~322 MB **não** degradam a latência de leitura de forma mensurável;
  - o diferencial de ~1 ms na faixa alta está dentro de ~1,3 % e no limite do piso A/A;
  - a latência alta de H1 não vem do tamanho de partição (as partições de H1 são de < 1 MB), mas do padrão de acesso da variante.
- **Ressalvas:**
  - o tamanho não é medido por leitura, é estimado;
  - o efeito de partições grandes sobre compactação e escrita aparece em T2: são 3× mais compactações nas variantes TS3, com o heap e o GC sem pausas registradas.

## 6. Manutenção e recursos (T2, T4, T8)

- **Compactação e flush:**
  - todas as 30 janelas S3 tiveram compactação ativa (D4);
  - por variante em 5 janelas: baseline 30 compactações e 90 flushes; H1 30 e 75; H2 e h_bdd6 90 e 255;
  - pendências máximas de 2.
- **Recursos:** sem swap, sem OOM e sem pausas de GC registradas. O pico de memória foi de 3,1–3,9 GB por nó-janela, abaixo do limite de 6 GiB.
- **Sensibilidade (T4):** em S3 não existem janelas sem compactação, então a comparação "sem compactação" fica vazia. Em S0/S1 nenhuma janela teve compactação.
- **Duração das fases (T8, médias S3):**
  - janela: 317 s (baseline), 330 s (H1), 595 s (H2/h_bdd6);
  - auditoria: 19,6 s (baseline/H1) e 32 s (TS3);
  - restore: 3,2 s e 5,6 s;
  - carga semente: 72–86 s (1 tabela) e 155–169 s (2 tabelas).

## 7. Calibração R5 (S0/S1, FASE D2)

- **Resultado:** descritivo, `DESCRIPTIVE_CONTINUE` contra A e contra B, sem inversões além do piso.
- **Conjunto de empate:** idêntico nas três máquinas.
- **Razões D/B:**
  - CML entre 0,89 e 1,20;
  - ingestão entre 0,83 e 1,04.
- **Pisos A/A em D:** S0 24,6 % e S1 12,3 %. Na A (Step 7) eram 11,6 % e 5,5 %, porque em escalas pequenas as latências de poucos ms são dominadas por ruído.
- **Arquivos:** `calibration/CALIBRATION_R5_D.json` e `CALIBRATION_R5_D_TABLE.csv`.

## 8. Integridade e reprodutibilidade

- **Freeze:** conferido antes de cada etapa.
- **Testes:** 16/16 unitários e o de integração D6/D7 passaram.
- **Corretude e auditorias:**
  - auditoria paginada de todos os registros em todas as tabelas físicas, com PASS em todas as execuções;
  - hash do snapshot restaurado idêntico ao do snapshot semente (D6).
- **Arquivos não modificados:**
  - nenhum arquivo do Step 1–8/8D foi alterado;
  - `HASHES_BEFORE.sha256` e `HASHES_AFTER.sha256` cobrem os arquivos versionados;
  - `git status` mostra apenas esta pasta como nova.
- **Dados:** os dados brutos grandes (outboxes `.sqlite.gz`, 3,7 GB em S3) ficam na máquina D e não entram no pacote. Os hashes de cada outbox estão em `CAMPAIGN_STATE.json`.

## 9. Ameaças à validade

- **D11:** o S3 TPCx só existe na máquina D. Comparações de S3 com S0/S1 de outras máquinas dependem da paridade (OK) e da calibração R5 (descritiva).
- **Escopo:** o resultado vale apenas para o subconjunto de 4 candidatos, não como regret global (D2), e só para um workload e um deadline.
- **Estimativa de partição:** o tamanho de partição por leitura é estimado, não medido (§5).
- **Diferenças pequenas:** H2 e h_bdd6 ficam 2,8 % e 5,3 % acima do baseline. Essas diferenças são estatisticamente distinguíveis, mas pequenas em termos práticos.
