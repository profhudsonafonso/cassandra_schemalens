# SCALES_BENCHMARKS — Step 1 de 8: auditoria de consistência e completude dos benchmarks TSDB

> Auditoria **descritiva**. Nenhum dado foi gerado, nenhum Cassandra foi iniciado, nenhum *harness* foi chamado e nada
> foi alterado em Stage 4–8, nas famílias TS0–TS8/M1–M5 ou no HBench. Os resultados históricos foram lidos só para
> saber **o que** foi medido (contagens, cobertura, verificação pelo oráculo); nenhuma latência foi usada para decidir
> qualquer coisa.
>
> Todos os números abaixo são recalculados a partir dos arquivos-fonte por `run_step01_audit.py` (saídas `01`–`10`
> nesta pasta) e conferidos por `tests/test_step01_audit.py`.

## 1. Objetivo

Antes de aumentar o volume de dados ou migrar para Cassandra multi-nó/RF 3, determinar exatamente que parte de cada
benchmark TSDB (IoT-Benchmark, TPCx-IoT, TSBS cpu-only) foi usada nos experimentos existentes. A auditoria separa a
completude em relação ao **workload congelado do SchemaLens** da completude em relação ao **benchmark upstream**.

## 2. Commit/branch auditados

| item | valor |
|---|---|
| base | `reorg/estrutura-reprodutivel` @ `d1f08478b52a82b5a7fa088ff990c9a845a02a6b`, idêntica a `origin/reorg/estrutura-reprodutivel` |
| branch de trabalho | `experiment/scales-tsdb-stepwise`, criada da base; `main` não foi tocada |
| alterações locais desconhecidas | nenhuma (`git status` limpo antes da auditoria) |
| controles offline (`reproduce_controls.json`) | `setup` 0 (1 s) · `env` 0 (0 s) · `test` 0 (7 s, 41 passed) · `verify` 0 (60 s, relocação + 4 freezes) · `analysis` 0 (376 s, todos os arquivos de análise V2/V3 idênticos) |
| não executados | `./reproduce.sh v2 …`, `./reproduce.sh v3` |

## 3. Definição de "benchmark completo"

Cada benchmark é classificado em oito dimensões independentes (A–H do enunciado). Dois campos ficam sempre separados:
`full_relative_to_frozen_schemalens_workload` e `full_relative_to_upstream_benchmark`. "Instâncias" significa objetos
de parâmetros **distintos** (hash do objeto normalizado). Execuções cronometradas repetidas da mesma instância são
contadas à parte e nunca como instâncias.

## 4. IoT-Benchmark

**Origem.** O gerador de dados é o oficial `thulab/iot-benchmark`, commit `62e0dc100e56443978c8b4c66472b1d8a7ef0238`
(`generateDataMode`). O manifesto da campanha B (`iot_benchmark/original/experiments/rev3_fase2/data/control_b/manifest.json`)
registra `DATA_SEED=531101`, `QUERY_SEED=531107`, 9 dispositivos, 2 sensores, `POINT_STEP=600 000 ms`, 600 *loops* e o
SHA-256 do CSV `047c269a…`. Esse SHA é **idêntico** ao do CSV medido
(`iot_benchmark/v2_protocolo_v1/frozen_design_B/phase_a1/outputs/normalized_double_readings.csv`).

**Workload congelado.** São 12 classes Q1–Q12 (`phase_a1/outputs/query_instances_pilot.json`). O mapeamento para o
upstream é **explícito no código** (`phase_a1/tools/official_query_capture.py`, dicionário `OPERATIONS`) e confere com
o `enum Operation` do commit `62e0dc10` (cópia em `evidence/iot_upstream_62e0dc10_Operation.java`):

| Q | operação upstream | Q | operação upstream |
|---|---|---|---|
| Q1 | `PRECISE_QUERY` ("PRECISE_POINT") | Q7 | `GROUP_BY_QUERY` |
| Q2 | `RANGE_QUERY` ("TIME_RANGE") | Q8 | `LATEST_POINT_QUERY` |
| Q3 | `VALUE_RANGE_QUERY` | Q9 | `RANGE_QUERY_ORDER_BY_TIME_DESC` |
| Q4 | `AGG_RANGE_QUERY` | Q10 | `VALUE_RANGE_QUERY_ORDER_BY_TIME_DESC` |
| Q5 | `AGG_VALUE_QUERY` | Q11 | `GROUP_BY_QUERY_ORDER_BY_TIME_DESC` |
| Q6 | `AGG_RANGE_VALUE_QUERY` | Q12 | `SET_OP_QUERY` ("SET_OPERATION") |

Os parâmetros vêm de `GenerateQueryWorkLoad` (API Java oficial), capturados pela ponte `SchemaLensQueryCapture.java`.
A ponte exclui `INGESTION`, `VERIFICATION_QUERY` e `DEVICE_QUERY`, ou seja, 12 das 15 operações do upstream.

**Instâncias.** Há **1 objeto de parâmetros por classe** (12 no total, todos com `native_sample_index = 0`). A captura
original tem exatamente 12 eventos (`evidence/iot_campaignB_native_queries.jsonl`); o SHA `59e3056b…` confere com o
`capture_sha256` das 12 instâncias. A V2 executou cada instância **300 vezes por variante** (5 repetições × 60 rodadas)
em 8 variantes, 28 800 execuções cronometradas no total. Isso são **300 repetições, não 300 instâncias**.

**Escala.** 9 dispositivos × 2 sensores DOUBLE × 3 000 instantes (600 s, 20,83 dias) = 54 000 células (27 000 linhas
largas). `PILOT_SCALE`.

**Espaço físico.** O espaço admissível da V2 tinha 6 coberturas; as 6, mais 2 baselines, foram medidas (verificação
completa). O espaço viável da V3 tem 3 deployments: as variantes com TS4 são excluídas pela regra D-V3-007. Os 3 foram
medidos na V2 com rotas idênticas e são reutilizados. HBench V3 = {TS2-U}.

**Corretude.** `source_oracle` (`…/SchemaLens_Native_Reference_V3_Addon/iot_pipeline/native_reference_v3.py`) é o
avaliador lógico do próprio pipeline sobre as linhas-fonte: independe das tabelas e planos Cassandra, mas não é uma
implementação independente. A equivalência com o SQL do IoTDB nunca foi verificada (`correctness_status` das
instâncias; `iot_benchmark_sql_verified = false` no manifesto A1). As 28 800 respostas passaram nesse oráculo.

| dimensão | valor |
|---|---|
| A upstream_source_fidelity | `OFFICIAL_KIT_ADAPTED` (dados oficiais; parâmetros oficiais traduzidos) |
| B workload_class_coverage | `FULL_FROZEN_WORKLOAD` (12/12 classes medidas) |
| C upstream_workload_scope | `SUBSET_OF_UPSTREAM_PROFILE` (12/15 operações; só DOUBLE; sem mix de operações) |
| D query_instance_coverage | 12 classes × **1** instância; 300 execuções por classe e variante |
| E data_scale_status | `PILOT_SCALE` |
| F candidate_space_coverage | `FULL_VIABLE_SPACE_KNOWN` |
| G measurement_coverage | `FULL_VIABLE_SPACE_MEASURED` |
| H correctness_status | `INTERNAL_ORACLE` |
| completo em relação ao workload congelado / ao upstream | **sim / não** |

Hipótese provisória: **confirmada com ressalvas.** O gerador é oficial para os dados, mas as consultas são uma
adaptação; as 12 classes estão cobertas; a escala é pequena; a diversidade de instâncias é mínima (1 por classe); o
espaço pequeno foi medido por completo.

## 5. TPCx-IoT

**Origem.** O kit TPCx-IoT **não** é usado. O workload é a hipótese "sensor-name-only / raw_read" dos Stages 1–3, e os
dados vêm do gerador determinístico do projeto (`stage9/experiment.py`, `events()`). O próprio repositório diz que o
experimento "must not be represented as compliant TPCx-IoT 2.1.2". Mantida a terminologia **research adaptation**.

**Workload congelado.** `inputs/workload/query_manifest.csv` tem exatamente 2 consultas, idênticas às do snapshot de
entrada dos Stages 1–3:
- `Q_INGEST` (INSERT, `SOURCE_DEFINED`);
- `Q_READ_2_WINDOWS` (SELECT, `predicate_confidence = ASSUMPTION_TO_VERIFY_IN_KIT`).

A cadeia está completa: ativação com 2 linhas (`03_ts_activation_matrix.csv`), 5 CandidateSpecs, 5 QueryPlans (todos
de `Q_READ_2_WINDOWS`), 5 WritePlans (todos de `Q_INGEST`) e 9 deployments completos no Stage 8.

**`Q_READ_AVG/COUNT/MIN/MAX`.** Os quatro `.sql` existem em `inputs/workload/sql/`, mas **não fazem parte do workload
congelado**: não estão no `query_manifest.csv` nem no snapshot dos Stages 1–3. São a variante alternativa
`aggregate_templates` (fonte `SECONDARY_ACADEMIC`), exercitada só pelo teste unitário `tests/test_tpcx_iot.py`.
Classificação: artefato alternativo não utilizado; nenhuma medição.

**Instâncias.** `Q_READ_2_WINDOWS` tem **120 sondas distintas** por execução (sensor, janela recente, janela
histórica): 40 por sensor, posicionamento determinístico por hash, sem duplicatas. O mesmo cronograma é reexecutado em
cada repetição, então cada sonda roda 5 vezes por variante: 600 leituras por variante, 7 200 no total (12 variantes).
`Q_INGEST` ingere 3 780 eventos por execução (2 estações × 3 sensores × 630 passos) e é medido como vazão de ingestão.

**Escala.** 2 estações × 3 sensores × 630 s, *padding* de 900 B. `PILOT_SCALE`.

**Espaço físico.** 9 deployments completos (Stage 8 = V3). Todos foram medidos na V2, mais o baseline lógico e 2
réplicas A/A. HBench V2 = 5; HBench V3 = 2.

**Corretude.** `expected_rows_from_watermark` ("Independent narrow-slice oracle") regenera os eventos do gerador sem
usar planos ou tabelas: `INDEPENDENT_ORACLE`. As 7 200 leituras passaram.

| dimensão | valor |
|---|---|
| A | `RESEARCH_REIMPLEMENTATION` |
| B | `FULL_FROZEN_WORKLOAD` (2/2) |
| C | `RESEARCH_ADAPTATION` |
| D | 2 classes; leitura: 120 sondas distintas × 5 repetições; ingestão: 3 780 eventos/execução |
| E | `PILOT_SCALE` |
| F | `FULL_VIABLE_SPACE_KNOWN` |
| G | `FULL_VIABLE_SPACE_MEASURED` |
| H | `INDEPENDENT_ORACLE` |
| completo em relação ao workload congelado / ao upstream | **sim / não** |

Hipótese provisória: **confirmada.** Adaptação de pesquisa; workload = Q_INGEST + Q_READ_2_WINDOWS; os 9 deployments
V3 medidos; escala piloto; não é execução certificada do TPCx-IoT.

## 6. TSBS

**Origem.** Os dados vêm do gerador oficial `tsbs_generate_data` (`timescale/tsbs` @ `8323e59c74027b108f4ad5ec5d3e498b0101a02e`).
O `tsbs_build_info.txt` registra o módulo `v0.0.0-20260527045238-8323e59c7402`. A geração usou `--use-case=cpu-only
--scale=40 --log-interval=600s`, 36 h, semente 20261117, e o SHA dos dados confere com o pré-registro V2.

**Escopo upstream.** No commit fixado, `cmd/tsbs_generate_queries/main.go` (cópia em `evidence/`) define
`useCaseMatrix["cpu-only"] = useCaseMatrix["devops"]`, com **16 tipos de consulta**, e um caso de uso `iot` (13 tipos).
Os 16 *templates* do SchemaLens (`query_manifest.csv`) são exatamente os 16 do `cpu-only`, inclusive
`cpu-max-all-32-24`. `selected_upstream_use_case = cpu-only` → **`FULL_SELECTED_CPU_ONLY_PROFILE`**. Isso **não** é
"TSBS completo": os casos de uso `devops` (mesmas consultas, modelo de dados com 9 medições) e `iot` não foram usados.

**Instâncias.** `data/query_instances.json` tem 96 chaves de instância: 16 *templates* × 3 × 2 coortes (natural e
alinhada). Como objetos de parâmetros distintos:
- 15 *templates* têm 6 instâncias distintas cada;
- **Q15 `lastpoint` tem 1** (não há parâmetro livre; as 6 chaves são idênticas);
- total: **91 pares (template, parâmetros) distintos** e 88 objetos globais distintos (janelas iguais entre *templates*).

As instâncias são geradas pelo gerador do próprio projeto (`stage9/instances.py`, semente 20261118), **não** pelo
`tsbs_generate_queries`. Execuções:
- V3: 20 por chave de instância e variante (4 por repetição × 5); 1 560 por (*template*, coorte); 49 920 no total.
- V2: 720 por (*template*, coorte); 23 040 no total.

**Escala.** 40 hosts × 10 métricas × 216 instantes (600 s, 36 h) = 8 640 observações = 86 400 células. `PILOT_SCALE`.

**Espaço físico.** O espaço admissível da V2 tinha 26 deployments (2 do perfil *conservative* e 24 do
*conditional_aligned*), dos quais a V2 mediu 10 coberturas, mais o baseline e a A/A. A V3 não usa perfis (as guardas
de execução são avaliadas por instância) e tem 24 deployments viáveis. Os mesmos 24 conjuntos de tabelas aparecem nos
24 do perfil *conditional* da V2. **A V3 mediu os 24**, mais o esquema original `series_bigint` e uma réplica A/A
(26 variantes, 5 repetições, guarda de isolamento aprovada nas 5). Os 2 deployments do perfil *conservative* (TS0;
TS0+TS2) não existem como deployments distintos na V3, porque as mesmas tabelas estão no espaço V3 com outras rotas.

**Corretude.** `tsbs_v1/oracle.py` é independente: não importa planner, runtime nem materializer. As 49 920 respostas
V3 passaram. Antes do freeze, 125 pares (instância, rota) foram validados offline.

| dimensão | valor |
|---|---|
| A | `OFFICIAL_KIT_ADAPTED` (gerador oficial de dados; instâncias de consulta reimplementadas) |
| B | `FULL_FROZEN_WORKLOAD` (16/16) |
| C | `FULL_SELECTED_UPSTREAM_PROFILE` = `FULL_SELECTED_CPU_ONLY_PROFILE` |
| D | 16 *templates*; 3 chaves/*template*/coorte; 91 pares distintos (lastpoint = 1); 20 execuções/chave/variante |
| E | `PILOT_SCALE` |
| F | `FULL_VIABLE_SPACE_KNOWN` |
| G | `FULL_VIABLE_SPACE_MEASURED` (V3) |
| H | `INDEPENDENT_ORACLE` |
| completo em relação ao workload congelado / ao upstream | **sim / não** |

Hipótese provisória: **confirmada com uma correção.** "3 instâncias/*template* × 2 coortes" vale para as chaves; em
objetos distintos o `lastpoint` tem 1. O gerador é oficial só para os dados.

## 7. Comparação cruzada

| | IoT-Benchmark | TPCx-IoT | TSBS cpu-only |
|---|---|---|---|
| A fidelidade upstream | OFFICIAL_KIT_ADAPTED | RESEARCH_REIMPLEMENTATION | OFFICIAL_KIT_ADAPTED |
| B classes congeladas | 12/12 | 2/2 | 16/16 |
| C escopo upstream | SUBSET (12/15 ops) | RESEARCH_ADAPTATION | FULL_SELECTED_CPU_ONLY_PROFILE |
| D instâncias distintas | 1 por classe | 120 leituras + 3 780 eventos | 6 por *template* (lastpoint 1) |
| E escala | piloto: 54 000 células | piloto: 3 780 eventos | piloto: 86 400 células |
| F/G espaço | 3 viáveis V3 / 3 medidos | 9 / 9 | 24 / 24 |
| H oráculo | INTERNAL | INDEPENDENT | INDEPENDENT |
| freeze V3 | VERIFIED | VERIFIED | VERIFIED |
| medição V3 | reuso V2 | reuso V2 | campanha nova |

## 8. O que já é completo

* Cobertura de **todas** as classes/templates do workload congelado nos três benchmarks: medidas e conferidas pelo oráculo.
* Medição de **todo** o espaço viável V3 nos três (3, 9 e 24 deployments). As afirmações de preservação da V3 não
  dependem de deployments não medidos.
* TSBS: o perfil `cpu-only` do upstream está completo (16/16 tipos).
* Freezes V3 parseáveis e verificados (`08_freeze_verification.json`), com a atestação de relocação aprovada.

## 9. O que é apenas piloto/corte

* **Escala de dados** nos três: 54 000 células (IoT), 3 780 eventos (TPCx), 86 400 células (TSBS).
* **Diversidade de instâncias**: 1 por classe no IoT; 6 por *template* no TSBS; 3 sensores no TPCx.
* **Escopo upstream**: no IoT, 12/15 operações, só DOUBLE e sem mix; no TSBS, só `cpu-only`; no TPCx, adaptação.
* **Fidelidade das consultas**: nenhum dos três reproduz a sequência de consultas do gerador upstream. O IoT usa 1
  amostra traduzida, o TSBS usa um gerador próprio de instâncias, e o TPCx não usa kit.

## 10. O que pode ser corrigido sem reativar famílias (`SAFE_WITHOUT_REACTIVATION`)

* Aumentar a escala com o mesmo gerador e a mesma semântica de consulta:
  * IoT: `DEVICE_NUMBER`, `LOOP`;
  * TPCx: estações, sensores, passos;
  * TSBS: `--scale`, período, `--log-interval`.
* Aumentar o número de instâncias das classes já congeladas:
  * IoT: capturar N > 1 amostras por operação com a mesma ponte (argumento `repetitions`, até 10 000);
  * TSBS: mais instâncias por *template*, de preferência emitidas pelo `tsbs_generate_queries` oficial;
  * TPCx: mais leituras no mesmo cronograma.

  É preciso verificar que a semântica não muda. Por exemplo, no TSBS as janelas alinhadas mudam qual rota é válida
  por instância, sem mudar a ativação.
* Validar o oráculo do IoT contra a semântica do SQL do IoTDB.
* Versionar a captura de consultas e a configuração de geração do IoT (já copiadas para `evidence/`).

## 11. O que exigiria nova ativação SchemaLens (`REQUIRES_SCHEMA_REACTIVATION`)

* IoT: incluir `INGESTION`/`DEVICE_QUERY` como classes de workload ou outros tipos de dado além de DOUBLE.
* TSBS: trocar `cpu-only` pelo modelo de dados `devops` (9 medições) ou pelo caso de uso `iot`.
* TPCx: ligar ao kit oficial (semântica de consulta diferente) ou ativar os templates `Q_READ_AVG/COUNT/MIN/MAX`.

## 12. Recomendação para o Step 2

1. Definir os eixos de escala dos três benchmarks **sem mudar a semântica de consulta** (só `SAFE_WITHOUT_REACTIVATION`),
   com os mesmos geradores: IoT `generateDataMode`; TSBS `tsbs_generate_data --use-case=cpu-only`; TPCx `events()`.
2. Aumentar a diversidade de instâncias antes de aumentar o volume, porque é o maior gargalo do IoT (1 por classe).
   No TSBS, considerar parâmetros emitidos pelo `tsbs_generate_queries` oficial para as mesmas 16 classes.
3. Manter o HBench V3 congelado e o espaço viável conhecido (3/9/24) como referência. Qualquer mudança de escala que
   altere contagens do Stage 7 deve passar pelo mesmo Stage 7/8 V3, com novo freeze, sem reutilizar latências antigas.
4. Registrar a correção de proveniência do IoT, versionando a captura.

## 13. Bloqueios

Nenhum bloqueio para concluir o Step 1. Observações:
* A captura de consultas e o checkout Java do IoT existem fora do repositório
  (`schemalens_rev3_new_java_B_20261105_193618/java_work`). Foram copiados para `evidence/` para que esta auditoria seja
  verificável offline.
* Os tipos de consulta do TSBS foram verificados contra o `main.go` do commit fixado, baixado do GitHub
  (`evidence/tsbs_upstream_8323e59c_cmd_tsbs_generate_queries_main.go`, licença MIT).
