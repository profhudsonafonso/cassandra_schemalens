# Q8: evidência histórica (E5) e planos de execução atuais (Step 8D)

Nenhuma medição nova; o E5 **não** foi repetido.

## 1. E5 histórico (`iot_benchmark/v2_protocolo_v1/frozen_design_B/SchemaLens_Rev2_E5_TS0_Q8_Control/`)

**Desenho:** experimento exploratório pós-hoc sobre a TS0 da Rev2, com `PRIMARY KEY ((device_id, sensor_name), timestamp_ms)` e
`CLUSTERING ORDER BY (timestamp_ms DESC)`. Compara dois planos sobre a mesma tabela física:
- **A (`FULL_SCAN`):** `SELECT timestamp_ms,value_double FROM ts0_iot_raw WHERE device_id=%s AND sensor_name=%s`, o executor do
  Stage 9 original;
- **B (`DESC_LIMIT1`):** a mesma consulta com `LIMIT 1`.

**Protocolo:** 200 pares, blocos AB/BA embaralhados, aborto se o fallback de NULL for necessário e equivalência com o oráculo Java.

**Achado que motivou o E5:** o Stage 7 Rev2 previa 2 chamadas e 2 linhas, mas o Stage 9 executou 2 chamadas e consumiu 3000 linhas.

**Estado:** o repositório contém código, README e testes (`tests/test_e5.py`), mas **nenhum arquivo de resultado do E5**. O
resultado numérico do E5 é **UNAVAILABLE** localmente e não é citado.

## 2. Planos efetivamente executados no Step 7 (V3; `Q8_PLAN_COMPARISON.csv`, rastreado nos `raw_latencies.csv`)

| variante | plano | tabela (PK; clustering) | caminho | chamadas | linhas consumidas | ms S0 / S3 |
|---|---|---|---|---|---|---|
| BASELINE_ORIGINAL | BASELINE_FULL_OR_RANGE | iot_reference_table ((device_id); ts DESC) | varredura da partição inteira (sem limite de tempo para Q8) | 1 | 3000 | 22,44 / 22,15 |
| BASELINE_Q8_OPTIMIZED | BASELINE_Q8_DESC_SPARSE | iot_reference_table | descendente esparso (para no último não-nulo por sensor; `fetch_size=16`) | 1 | 1 | 0,83 / 0,91 |
| HBench #1 R3H_38939db96444 | TS2U_DESC_SPARSE | ts2_iot_wide_unbucketed ((device_id); ts DESC) | descendente esparso | 1 | 1 | 0,84 / 0,92 |
| R3H_934e5af2474c | TS0_DESC_LIMIT1 | ts0_iot_raw ((device_id, sensor_name); ts DESC) | `LIMIT 1` por partição de sensor | 2 | 2 | 1,52 / 1,68 |
| R3H_d2ea1974de53 | TS2D_DESC_SPARSE | ts2_iot_wide ((device_id, bucket_day); ts DESC) | descendente esparso pelos dias em ordem decrescente | 1 | 1 | 0,86 / 0,94 |

**Código:**
- baselines: `iot_v1/measure.py` `execute` → `v4_rev2/runtime_helpers.read_wide` (`optimized_q8` só para `BASELINE_Q8_OPTIMIZED`);
- V3: `rev3/runtime.dispatch`, com `read_ts0_latest` (`TS0_LATEST`) e `read_wide`.

**Semântica:** a Q8 pede o último par (timestamp, valor) observado por (dispositivo, sensor).
- **TS0:** só existem linhas para células observadas, então a primeira linha descendente já é o último valor; se aparecesse um
  NULL, haveria um fallback para varredura completa, que foi registrado e **não ocorreu**: 0 fallbacks.
- **TS2 / referência:** a iteração pula NULLs até encontrar um valor por sensor. Os datasets IoT não têm células NULL
  (`VALUE_SIZE_AUDIT.csv`: `null_cells` = 0), então o plano esparso sempre consumiu 1 linha.

**Oráculo:** 100% das execuções de Q8 de todas as variantes e escalas conferem.

**Limites de interpretação:**
- "chamadas" são chamadas Python `Session.execute`. Não equivalem a requisições de rede: a paginação com `fetch_size` pode gerar
  mais de uma requisição, e um `break` antecipado abandona as páginas seguintes.
- "linhas consumidas" são registros iterados pelo cliente. Não equivalem a linhas, células, tombstones ou SSTables lidas
  internamente pelo Cassandra.

## 3. E5 × V3: correspondência e diferenças

- **Igual:** o plano B do E5 é a mesma string CQL que `rev3.runtime.TS0_LATEST` (TS0_DESC_LIMIT1).
- **Diferenças:**
  - o E5 **aborta** se o fallback de NULL for necessário; a V3 faz o fallback e o registra;
  - o E5 mede só a TS0 da Rev2 num keyspace Rev2; o Step 7 mede 5 planos em RF3 S0–S3;
  - o catálogo V3 (`15_executable_plan_catalog.json`) contém os dois planos da TS0, `TS0_FULL_SCAN` (proxy de 6000 linhas) e
    `TS0_DESC_LIMIT1` (2 linhas). O seletor plan-aware escolhe `DESC_LIMIT1`, então a implantação TS0 da V3 já incorpora a lição
    do E5.

## 4. Quanto da melhoria vem da Q8 (`Q8_CONTRIBUTION.csv`, a partir de `QUERY_CLASS_RESULTS.csv`)

| escala | comparação | fração da diferença devida à Q8 | razão HBench#1 / baseline (12 classes) | razão sem a Q8 (11 classes) |
|---|---|---|---|---|
| S0 | BASELINE_ORIGINAL | 101,9% | 0,828 | 1,004 |
| S1 | BASELINE_ORIGINAL | 99,5% | 0,827 | 0,999 |
| S2 | BASELINE_ORIGINAL | 102,3% | 0,835 | 1,005 |
| S3 | BASELINE_ORIGINAL | 101,6% | 0,830 | 1,003 |
| S0–S3 | BASELINE_Q8_OPTIMIZED | n/s (diferença ≈ 0) | 0,994–1,001 | 0,994–1,001 |

**Conclusão:**
- **Origem do ganho:** os ~17% de melhoria do HBench #1 sobre a referência original são, **inteiramente**, efeito do plano de
  acesso da Q8 (3000 linhas → 1 linha). Nas outras 11 classes a razão é 1,00 ± 0,005, e contra a mesma tabela de referência com o
  plano Q8 otimizado o HBench #1 empata (razão 0,994–1,001).
- **Formulação a evitar:** "o esquema TS2 escolhido é 17% mais rápido que o esquema de referência".
- **Formulação correta:** "a vantagem medida vem do caminho de acesso da Q8, que a metodologia plan-aware seleciona; com o mesmo
  caminho, esquema de referência e HBench são equivalentes".
