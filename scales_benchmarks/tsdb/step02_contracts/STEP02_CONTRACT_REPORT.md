# SCALES_BENCHMARKS — Step 2 de 8: enriquecimento do workload congelado e contrato de escala (TSDB)

> Etapa **offline**. Nenhum Cassandra foi iniciado, nenhum benchmark foi executado e nenhum dataset S1–S3 foi gerado.
> Nada mudou nas famílias TS0–TS8/M1–M5, na ativação, nos CandidateSpecs, QueryPlans, WritePlans, no Stage 7/8 V3, na
> fronteira de Pareto, no HBench ou na DDL: os hashes antes/depois são idênticos (seção 11).
>
> Reprodução: `scales_benchmarks/tsdb/step02_contracts/run_step02_contracts.sh`. Testes: `tests/test_step02_contracts.py` (14/14).

## 1. Objetivo

Preparar os três experimentos TSDB (IoT-Benchmark, TPCx-IoT, TSBS cpu-only) para testes de escala futuros sem alterar a
semântica dos workloads congelados:

```
mesma semântica de workload + mesmo universo de projetos físicos + mesmo HBench congelado
+ mais diversidade de parâmetros + um eixo de escala de dados declarado
```

O RUBiS está fora do escopo.

## 2. Achados do Step 1 usados

A integridade do Step 1 foi verificada, mas o Step 1 não foi refeito (`01_step01_integrity_check.json`):
- SHA-256 de todos os arquivos e evidências;
- 12/12 testes do Step 1 passando;
- o SHA da captura IoT da campanha B (`59e3056b…`) confere com o `capture_sha256` das 12 instâncias congeladas.

Fatos usados:

| benchmark | fato do Step 1 | uso no Step 2 |
|---|---|---|
| IoT | 12 classes, **1** instância de parâmetros por classe, 300 repetições | enriquecer as **mesmas** 12 classes |
| IoT | correção = `INTERNAL_ORACLE`, `iot_benchmark_sql_verified = false` | campo de *follow-up*, não bloqueante |
| TPCx | `RESEARCH_REIMPLEMENTATION`; workload = `Q_INGEST` + `Q_READ_2_WINDOWS`; 120 sondas; 3 780 eventos | congelar o contrato de consulta |
| TSBS | `cpu-only`, 16/16 *templates*, 91 pares distintos, gerador de instâncias do projeto | comparar com o `tsbs_generate_queries` oficial |
| todos | escala `PILOT_SCALE`; freezes V3 `VERIFIED` | eixo de escala; hashes de referência |

## 3. Robustez da seleção congelada

A campanha de escala principal é **`FROZEN_SELECTION_ROBUSTNESS`**:

```
HBench V3 original + mesmas classes de workload + mais dados        (Stage 7/8 NÃO são reexecutados)
```

A pergunta é se as alternativas que o SchemaLens preservou antes do benchmark continuam competitivas quando só a
cardinalidade dos dados cresce. Uma **`SCALE_AWARE_RESELECTION`**, que reexecutaria o Stage 7/8 em cada escala, é
outro estudo e fica fora do escopo. Todos os contratos gravam `stage7_reselection = false`.

**Topologia futura** (só documentação; nada foi implementado):
- principal: **3 nós, RF = 3**;
- opcional: **6 nós, RF = 3**.

Não foi criado nenhum *docker compose*.

## 4. Enriquecimento das consultas do IoT

**Fonte.** É a mesma API oficial já usada: `GenerateQueryWorkLoad` (`thulab/iot-benchmark` @ `62e0dc10`), com a
configuração da campanha B **copiada byte a byte** (`QUERY_SEED = 531107`, cliente 0) e a mesma tradução
`official_query_capture.py::representative_queries`, sem alteração.

**Por que um bridge novo.** O gerador mantém **RNGs compartilhados** (`queryDeviceRandom` e `querySensorRandom`,
semeados com `QUERY_SEED + clientId`). Pedir N > 1 amostras ao bridge original (laço "por operação, depois por amostra")
deslocaria a sequência e mudaria as instâncias congeladas. Por isso criei `SchemaLensQueryCaptureRounds` (classe nova;
a original não foi tocada), que itera "por rodada, depois por operação". Com isso:
- a **rodada 0 é byte a byte idêntica** à captura congelada (verificado), e as 12 instâncias traduzidas são iguais a
  `query_instances_pilot.json`. A instância congelada de cada classe é a `Qx_I00`;
- as rodadas seguintes fornecem novos objetos de parâmetros para **as mesmas 12 operações**. `INGESTION`,
  `VERIFICATION_QUERY` e `DEVICE_QUERY` continuam excluídas.

Não existe semente por instância no upstream. A identidade de cada instância é (QUERY_SEED, cliente 0, índice da rodada),
gerada numa única execução determinística da JVM (200 rodadas, 2 400 objetos nativos).

**Seleção.** Por classe, tomo os 20 primeiros objetos de parâmetros **distintos** (hash do objeto normalizado), na ordem
das rodadas. Todo objeto passa pela guarda semântica antes de ser contado.

**Guarda semântica.** A assinatura estrutural registra:
- operação upstream;
- ordenação (ASC, DESC, LATEST);
- número de dispositivos e de sensores;
- predicado temporal (ponto ou intervalo) e largura da janela;
- predicado de valor;
- agregação e *group by*;
- operação de conjunto, com o número de operandos e o número de dispositivos por operando.

Ela precisa ser igual à da instância congelada da classe; caso contrário, o objeto é rejeitado.

**Resultado** (`04_iot_query_instance_catalog.json`):

| classe | instâncias | observação |
|---|---|---|
| Q1–Q4, Q6–Q12 | 20 cada | meta atingida |
| **Q5** `AGG_VALUE_QUERY` | **9** | sem parâmetro temporal: o domínio é só o dispositivo (9). `UNAVAILABLE_DISTINCT_SAMPLES` |
| **Total** | **229** de 240 | |

- **Rejeições:** 19 amostras de **Q12** foram rejeitadas porque os dois operandos sortearam o *mesmo* dispositivo
  (1 dispositivo distinto em vez de 2, o que muda o padrão de acesso físico). Ainda assim Q12 chegou a 20 instâncias
  válidas.
- **Guarda:** 100% das 229 instâncias têm assinatura igual à congelada.

**Achado.** A instância congelada **Q1_I00** (ponto `1704067200000` = 00:00) fica **antes** do primeiro ponto dos dados
(00:10), então não alcança nenhuma linha. O Q1 medido na V2/V3 sempre devolveu resultado vazio. As 19 novas
instâncias de Q1 alcançam 2 linhas cada. Isso decorre do parâmetro de execução (mesma estrutura). Fica registrado, sem
alteração, para decisão no Step 3: por exemplo, reportar as métricas de Q1 com e sem `I00`.

**Correção (follow-up).** Toda instância carrega `requires_upstream_semantic_validation = true`. Uma tarefa futura de
correção precisa:
1. executar os 229 objetos como SQL do dialeto *table* do IoTDB (cliente `iotdb-2.0` do mesmo commit) sobre os mesmos
   dados;
2. comparar cada resultado com o `source_oracle`, considerando a tradução documentada do limite superior exclusivo
   (`end + 1`);
3. dar atenção especial a Q8 (projeção e nulos do *latest point*) e a Q12 (semântica da união e duplicatas);
4. emitir um veredito por classe.

Em caso de divergência, quem se corrige é o oráculo, não o workload nem o HBench. Isso **não bloqueia** o contrato de
escala.

## 5. Fidelidade das consultas do TSBS

O `tsbs_generate_queries` **oficial** (commit `8323e59c`, `--use-case=cpu-only --scale=40`, mesma janela de dados,
20 consultas por tipo) foi executado num contêiner descartável `golang:1.22.5` (`--rm`, sem Cassandra). As consultas
foram decodificadas do formato gob para JSON. O formato `timescaledb` foi usado como fonte semântica, porque traz o SQL
completo dos 16 tipos. As fontes upstream de construção de consultas e do simulador `cpu-only` foram copiadas para
`tsbs_fidelity/upstream_src/`.

| classificação | templates |
|---|---|
| `SEMANTICALLY_EQUIVALENT` | `lastpoint` (sem parâmetro livre nos dois lados) |
| `PARAMETERIZATION_DIFFERENT_BUT_SAFE` | os outros 15 |
| `SEMANTIC_DIFFERENCE` / `UNVERIFIED` | nenhum |

**Verificações estruturais** em cada um dos 320 objetos oficiais:
- número de hosts e métricas (as *n* primeiras da lista fixa de CPU);
- largura da janela;
- agregação (MAX/AVG) e *bucket* (1 min / 1 h);
- `usage_user > 90.0` em `high-cpu-*`;
- `ORDER BY minute DESC LIMIT 5`, só com limite superior, em `groupby-orderby-limit`;
- última linha por host, sem janela, em `lastpoint`.

Todas conferem com os *templates* congelados.

**A diferença está só na parametrização:**
- o upstream sorteia o início da janela com resolução de **microssegundos** pelo PRNG do Go; a coorte *natural* do
  projeto sorteia segundos inteiros;
- a coorte *aligned* (fronteiras de minuto/hora, que habilitam TS5/TS6) é um controle do próprio projeto;
- a amostragem de hosts é da mesma família de distribuição, com PRNG diferente.

**Limitação upstream:** o formato `cassandra` do gerador oficial **não suporta `high-cpu-all`** (pânico em
`main.go:96`); os outros 15 tipos funcionam nesse formato.

**Recomendação (não ativada):** `future_query_instance_source = OFFICIAL_TSBS_QUERY_GENERATOR`. A troca pertence a uma
etapa de *freeze* explícita, que precisaria redeclarar a política da coorte alinhada (guardas de execução TS5/TS6). O
contrato de escala do Step 2 **mantém as instâncias congeladas do projeto** (`data/query_instances.json`).

## 6. Contrato congelado do TPCx-IoT

Arquivo `06_tpcx_query_contract.json`.

**Classes congeladas:** exatamente `Q_INGEST` e `Q_READ_2_WINDOWS`.
- `Q_READ_AVG/COUNT/MIN/MAX` existem como `.sql` alternativos, mas **não** estão no manifesto e **não** foram ativados.
- O kit oficial TPCx-IoT não foi conectado.

**Leitura em duas janelas:**
- parâmetros: `sensor_name`, janela recente e janela histórica;
- janelas **fechadas** de 5 s;
- janela recente = `[watermark − 5 s, watermark]`;
- janela histórica: termina `gap` ms antes da recente, com `gap` determinístico por hash, dentro do horizonte de
  1 800 s (gaps observados: 972 a 527 720 ms);
- escopo = **todo o rol de estações** (predicado só pelo nome do sensor).

**Cronograma:** `schedule_by_step`, com 120 leituras por execução nos *checkpoints* pós-*commit*; sensor =
`j mod 3`. É o mesmo em toda repetição.

**Concorrência:** 2 *threads* de leitura e 10 leituras de aquecimento; as leituras usam um *watermark* de passos já
confirmados enquanto a ingestão continua.

**Identidade dos dados:**
- `ST{estação:03}`, `sensor_{sensor:03}`;
- `event_ts = BASE_MS + passo × 1 000`;
- *padding* de 900 B.

**Oráculo:** `expected_rows_from_watermark`, que é independente (regera os eventos das janelas).

## 7. Eixos de escala

Em cada benchmark só **um** eixo varia: a cardinalidade de entidades. Horizonte temporal, intervalo, janelas e
semântica das consultas ficam fixos.

| benchmark | eixo | fórmula (verificada) |
|---|---|---|
| IoT | `DEVICE_NUMBER` | células = dispositivos × 2 sensores × (`LOOP` 600 × `BATCH_SIZE_PER_WRITE` 5 = 3 000 pontos) |
| TPCx | estações | eventos = estações × 3 sensores × 630 passos (130 + 500) |
| TSBS | `--scale` (hosts) | observações = hosts × 216 (36 h / 600 s); células = observações × 10 métricas |

As fórmulas saem dos parâmetros do gerador e reproduzem o S0 atual:
- IoT: CSV com 54 000 linhas;
- TPCx: `events()` congelado conta 3 780 eventos em S0 e 37 800 em S1 (só contagem em memória; nada persistido);
- TSBS: o arquivo de dados tem 86 400 linhas de série (uma por célula) e o pré-registro tem 8 640 observações.

## 8. Valores S0–S3 (pontos de calibração)

| benchmark | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| IoT (dispositivos → células) | 9 → 54 000 | 90 → 540 000 | 900 → 5 400 000 | 9 000 → 54 000 000 |
| TPCx (estações → eventos) | 2 → 3 780 | 20 → 37 800 | 200 → 378 000 | 2 000 → 3 780 000 **(\*)** |
| TSBS (hosts → células) | 40 → 86 400 | 400 → 864 000 | 4 000 → 8 640 000 | 40 000 → 86 400 000 |

**S0/S1/S2/S3 ≠ V20/V60.** São só pontos de calibração. V20 e V60 vão ser derivados depois, a partir do uso de
armazenamento observado no Cassandra. Nenhum código do Step 2 supõe que S2 = 20% ou S3 = 60%.

(\*) **Bloqueio declarado:** o gerador congelado do TPCx rejeita mais de 500 estações (`stage9.experiment.events` e
`stage91.cli`: `1 ≤ stations ≤ 500`). TPCX-S3 fica com `generator_supported = false` até uma decisão explícita
posterior (por exemplo, um *wrapper* de geração particionada). O código congelado não foi alterado.

## 9. O que permanece fixo

- **Classes de workload e instâncias de consulta**, iguais em todas as escalas:
  - IoT: 229 objetos (os dispositivos `d_0…d_8` e o horizonte de 20,83 dias existem em toda escala);
  - TPCx: 120 sondas;
  - TSBS: 96 chaves com hosts `host_0…host_39`.
- **Universo de projetos físicos** (3 / 9 / 24 deployments viáveis) e **HBench V3** (1 / 2 / 5), referenciados por
  SHA-256 em cada contrato.
- **Parâmetros temporais:**
  - IoT: 2 sensores DOUBLE, 3 000 pontos, 600 s;
  - TPCx: 3 sensores, 630 passos de 1 s, 900 B;
  - TSBS: `cpu-only`, 10 métricas, 600 s, 36 h.
- **Sementes:**
  - IoT: `DATA_SEED` 531101, `QUERY_SEED` 531107;
  - TSBS: dados 20261117, instâncias 20261118.
- **Geradores:**
  - IoT: `62e0dc10`;
  - TSBS: `8323e59c`;
  - TPCx: gerador de pesquisa congelado.

## 10. O que muda

- **Só a cardinalidade de entidades:** `DEVICE_NUMBER`, estações ou `--scale`.
- **O trabalho das consultas "todas as entidades" cresce por definição**, o que é esperado:
  - TSBS: `double-groupby-*`, `high-cpu-all`, `lastpoint` e `groupby-orderby-limit`;
  - TPCx: cada leitura cobre todo o rol de estações; 22 linhas por leitura em S0, crescendo de forma linear.
- **No IoT, o catálogo de instâncias passa de 12 para 229 objetos.** Isso vale para campanhas futuras; nenhuma medição
  foi feita.

## 11. Integridade dos artefatos protegidos

Os hashes antes (`02`) e depois (`11`) foram tomados sobre 1 021 arquivos em 8 categorias:
- código do Stage 7/8 V3 (`methodology/unified_stage7_v3`);
- `frozen_design` dos 3 benchmarks: ativação, CandidateSpecs, QueryPlans, WritePlans e DDL;
- `v3_unified/prebenchmark` (saídas 00–12, `FROZEN.sha256`, HBench) e os pré-registros V3;
- saídas de medição existentes.

**Resultado: idênticos** (`protected_artifacts_changed = {}`). O *snapshot* de contêineres não mostra nenhum contêiner
Cassandra criado ou iniciado. O único contêiner usado foi o `golang:1.22.5` descartável, para o gerador de consultas
do TSBS.

## 12. Limitações

- IoT Q5 tem só 9 instâncias distintas possíveis com 9 dispositivos (domínio esgotado).
- A instância congelada Q1_I00 não alcança dados (seção 4).
- As instâncias IoT ainda não foram validadas contra o SQL do IoTDB (*follow-up* declarado).
- TSBS: a recomendação de usar o gerador oficial não foi ativada, e o formato `cassandra` upstream não gera
  `high-cpu-all`.
- TPCx: TPCX-S3 está bloqueado pela guarda de 500 estações. O TPCx continua sendo uma adaptação de pesquisa (sem o kit
  oficial, sem 200 tipos de sensor).
- Os contratos assumem que acrescentar dispositivos ou hosts não altera os dados das entidades já existentes. Isso será
  verificado no Step 3, ao gerar os dados.

## 13. Recomendações para o Step 3

1. Gerar S1 (e S2) com os geradores e comandos fixados nos contratos, mudando só o eixo declarado. Verificar que as
   linhas de `d_0…d_8` (IoT) e `host_0…host_39` (TSBS) são idênticas às do S0.
2. Decidir explicitamente o TPCX-S3: *wrapper* de geração particionada sem tocar no código congelado, ou limitar a
   escala a 500 estações.
3. Decidir, num *freeze* explícito, se o TSBS passa a usar o gerador oficial de consultas. Se passar, redeclarar a
   coorte alinhada.
4. Tratar a questão do Q1_I00 vazio na análise (reportar com e sem a instância).
5. Agendar a validação semântica IoT ↔ IoTDB como tarefa de correção separada.
6. Só depois disso medir o armazenamento observado no Cassandra para derivar V20/V60.
