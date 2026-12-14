# Proveniência do ranking do seletor (Step 8D)

## Como o seletor congelado ordena

Código: `methodology/unified_stage7_v3/selection.py`. Traços congelados em `*/v3_unified/prebenchmark/11_selection_trace.json`.

1. **Fronteira de Pareto analítica** (`front(points, AXES)`) sobre os eixos pré-benchmark (proxies de leitura, escrita e
   armazenamento).
2. **Seleção por diversidade estrutural** dentro da fronteira até `top_k`: a primeira escolha é o menor desempate; as seguintes
   maximizam tags estruturais novas (regra `PARETO_THEN_STRUCTURAL_DIVERSITY_THEN_TIEBREAK`). Quando a fronteira cabe em `top_k`,
   todos são mantidos (`PARETO_FITS_TOP_K_KEEP_ALL`).
3. **Ordem final do HBench** = `sorted(chosen, key=(balanced_structural_tiebreak, id))`.

`balanced_structural_tiebreak` = média, sobre os eixos, de valor / mínimo positivo do eixo no espaço inteiro. É explicitamente
"ordering / tie-break only — NOT a predicted latency".

| benchmark | regra | fronteira | selecionados | ordem do HBench (desempate) |
|---|---|---|---|---|
| IoT | PARETO_FITS_TOP_K_KEEP_ALL | 1 | 1 | V3IOT_ts2_iot_wide_unbucketed (1,000) |
| TPCx | PARETO_FITS_TOP_K_KEEP_ALL | 2 | 2 | h_119222012d4e (1,200), h_3f1449e05468 (1,402) |
| TSBS | PARETO_THEN_STRUCTURAL_DIVERSITY_THEN_TIEBREAK | 7 | 5 | 1,029; 1,038; 1,095; 1,104; 1,170 |

No TSBS, a ordem de escolha por diversidade (1º, 5º, 2º, 3º, 4º) **não** é a ordem do HBench. O rank do HBench é sempre a ordem do
desempate dentro do conjunto selecionado. O top-3 histórico usa essa ordem.

## O que o tau de Kendall histórico mede

`kendall_tau_score_vs_read` correlaciona `tiebreak[i]` com a leitura medida para **todas** as implantações viáveis, inclusive as
que o seletor descartou na etapa de Pareto e nunca ordenou. O ranking completo do seletor é lexicográfico: fronteira primeiro,
depois desempate (e diversidade dentro da fronteira). Por isso o valor histórico deve ser rotulado como **"correlação do componente
de desempate com a métrica medida"**, não como "correlação do ranking do seletor".

`SELECTOR_ORDER_TAU.csv` (tau-b, mesma implementação):

| cenário | escala | histórico (desempate) | lexicográfico (fronteira → desempate) | dentro da fronteira |
|---|---|---|---|---|
| IoT | S0–S3 | 1,00 | 1,00 | n/a (fronteira de 1) |
| TPCx | S0 / S1 | −0,23 / −0,29 | −0,11 / −0,17 | n/a (fronteira de 2) |
| TSBS natural | S0 / S1 | −0,01 / −0,08 | −0,04 / −0,05 | −0,43 / −0,24 |
| TSBS alinhada | S0 / S1 | 0,34 / 0,40 | 0,34 / 0,40 | 0,05 / 0,24 |

Nenhuma das variantes muda a conclusão qualitativa: a ordem analítica não prevê a ordem medida no TPCx nem no TSBS natural.

## Caso TPCx S1 (`TPCX_S1_CASE.csv`)

| implantação | papel | tabelas | leitura S0 / S1 (ms) | CQL/leitura S0 / S1 | ingestão S1 (ev/s) | desempate |
|---|---|---|---|---|---|---|
| h_119222012d4e | HBench rank 1 | ts0_series_raw | 5,79 / 41,73 | 4 / 40 | 250,6 | 1,200 |
| h_3f1449e05468 | HBench rank 2 | ts0_series_raw + ts3_sensor_3600s | 3,38 / 8,86 | 2 / 2 | 170,7 | 1,402 |
| h_bdd6bbdce69f | melhor medido S1 (fora do HBench) | ts1_series_60s + ts3_sensor_3600s | 3,63 / 8,75 | 2 / 2 | 175,8 | 1,403 |
| b_tpcx_logical_raw | baseline lógico externo | b_tpcx_logical_raw | 3,20 / 8,67 | 2 / 2 | 275,3 | n/a |

O rank 1 analítico lê uma partição por (estação, sensor). A leitura de 2 janelas faz 2 × estações chamadas `Session.execute`
(4 em S0, 40 em S1), e o regret do rank 1 analítico é de 71% em S0 e 377% em S1. A métrica de desempate o favoreceu por ter
menor armazenamento lógico e menos mutações; o eixo de requisições de leitura (4 contra 2 em S0) **não captura o crescimento
com o número de estações**. O membro #2 do HBench empata com o melhor medido e com o baseline externo.

Não se afirma que NoSE ou Chen/QPG produziriam a mesma recomendação analítica: isso não foi avaliado.
