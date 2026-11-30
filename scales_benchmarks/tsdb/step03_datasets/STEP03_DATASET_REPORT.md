# SCALES_BENCHMARKS — Step 3 de 8: geração e validação de datasets TSDB maiores

> Etapa **offline**:
> - nenhum Cassandra iniciado, nenhum cluster, nenhuma latência ou vazão medida;
> - nada alterado no Stage 3–8, no HBench nem na DDL (hashes idênticos, seção 14).
>
> Os datasets ficam em `scales_benchmarks_data/` (fora do git, 2,6 GB). Os manifestos e as evidências ficam nesta pasta.
> Reprodução: `run_step03_datasets.py before` → `run_generation.sh` → `run_step03_datasets.py validate` → `after`.
> Testes: `tests/test_step03_datasets.py` (14/14; junto com os Steps 1–2, 40/40).

## 1. Objetivo

Gerar datasets maiores nos eixos de escala congelados no Step 2 e provar que aumentar a escala muda **só a
cardinalidade de entidades**. O invariante central é S0 ⊂ S1 ⊂ S2 ⊂ S3: as entidades das escalas menores mantêm
exatamente os mesmos dados lógicos nas maiores.

## 2. Entradas e contratos

`01_contract_integrity.json`: **PASS**.

- **Integridade dos contratos:** contratos 07/08/09 do Step 2 com SHA-256 registrado; testes do Step 2 com 14/14.
- **Coerência:** fórmulas de escala coerentes; `FROZEN_SELECTION_ROBUSTNESS` e `stage7_reselection = false` nos três.
- **Referências congeladas:** os hashes do HBench e do espaço de candidatos conferem com os arquivos atuais.
- **Ajuste executável do TPCx:** `original_requested_S3 = 2000`, `executable_S3 = 500`, motivo
  `FROZEN_GENERATOR_NATIVE_LIMIT` (seção 7).

**Referências S0 regeneradas antes de escalar.** Validam o caminho de geração:

| benchmark | referência | resultado |
|---|---|---|
| IoT | gerador oficial com `DEVICE_NUMBER = 9` (S0R) contra o CSV congelado | as 54 000 tuplas normalizadas são **idênticas** |
| TSBS | `tsbs_generate_data --scale=40` (S0R) contra os arquivos congelados | conteúdo bruto e `double` **idênticos byte a byte** (descomprimidos) |
| TPCx | S0 gerado pela primeira vez como arquivo (antes só existia em memória) | 3 780 eventos |

## 3. Preflight de disco

`02_disk_preflight.json`.

- **Sistema de arquivos:** `/dev/nvme0n1p2` (ext4), 1 005,9 GB no total, **394,8 GB livres** no início.
- **Regra:** pular a escala se a sobra ficar abaixo de max(20 GiB, 20% da capacidade) = **201,2 GB**.
- **Estimativa:** ~8,5 GB para todas as escalas, com margem de 1,5× e temporários. A regra **passou sem desvio**.
- **Execução:** a regra foi reconferida antes de cada escala. Nenhuma ficou `SKIPPED_CAPACITY`.
- **Espaço:** livre ao final, 392,0 GB.

Na primeira tentativa (dia 19) havia só ~31 GB livres. A etapa ficou pausada por decisão sua até haver espaço; nada
foi gerado naquela ocasião.

## 4. Geração IoT

- **Gerador:** oficial `thulab/iot-benchmark` @ `62e0dc10` (`App`, `generateDataMode`), com a configuração da
  campanha B **byte a byte**.
- **Únicas linhas alteradas:** `DEVICE_NUMBER` e `FILE_PATH`. A invocação é a mesma da campanha B (`App -cf <conf>`).
- **Sementes e parâmetros fixos:** `DATA_SEED = 531101`, 2 sensores DOUBLE, 3 000 pontos, 600 s.
- **Formato:** CSV nativo `d_<n>/BigBatch_*.csv`.

| escala | dispositivos | células | bytes brutos | arquivos | tempo de geração |
|---|---|---|---|---|---|
| S1 | 90 | 540 000 | 9,37 MB | 542 | 2,8 s |
| S2 | 900 | 5 400 000 | 93,7 MB | 5 402 | 23,3 s |
| S3 | 9 000 | 54 000 000 | 937,4 MB | 54 002 | 222 s |

**Verificado em cada escala:**
- dispositivos e sensores (`s_0`, `s_1`);
- 3 000 pontos por (dispositivo, sensor) e intervalo único de 600 000 ms;
- timestamps mínimo e máximo iguais ao S0 (`1704067800000` e `+2999 × 600 s`);
- células = fórmula do contrato.

## 5. Validação de aninhamento IoT

`04_iot_nested_validation.json`.

- **Método:** as tuplas normalizadas (dispositivo, sensor, timestamp, valor) de `d_0…d_8`, ordenadas, com SHA-256 —
  independente da ordem dos arquivos.
- **Referência:** o CSV congelado da V2.
- **Resultado:** **NESTED_SCALE = PASS** em S1, S2 e S3 (54 000 tuplas idênticas em cada).

Com `DATA_CLIENT_NUMBER = 1`, o gerador oficial produz valores por dispositivo que não dependem de quantos
dispositivos existem.

## 6. Geração TPCx

- **Gerador:** o gerador congelado `stage9.experiment.events`, sem modificação, gravado em CSV gzip em blocos de 10
  passos.
- **Equivalência:** a concatenação dos blocos é igual a `events(steps=630)`, porque o gerador itera passo a passo.
- **Parâmetros fixos:** 3 sensores, 630 passos de 1 s, *padding* de 900 B.

| escala | estações | eventos | gzip | bytes lógicos não comprimidos | tempo |
|---|---|---|---|---|---|
| S0 | 2 | 3 780 | 0,13 MB | 3,69 MB | 0,1 s |
| S1 | 20 | 37 800 | 1,26 MB | 36,9 MB | 1,1 s |
| S2 | 200 | 378 000 | 12,6 MB | 369,5 MB | 10,8 s |
| S3 | **500** | 945 000 | 31,4 MB | 924,0 MB | 25 s |

## 7. TPCx S3: decisão pelo limite nativo

O gerador congelado rejeita mais de 500 estações (`1 ≤ stations ≤ 500`). Sem contornar essa guarda e sem *wrapper*
particionado, o S3 executável é **500 estações = 945 000 eventos**:

```
scale_contract_adjustment: original_requested_S3 = 2000, executable_S3 = 500, reason = FROZEN_GENERATOR_NATIVE_LIMIT
```

É uma correção de escala executável, não uma mudança de metodologia. A razão de cardinalidade S3/S0 é 250×, e não 1 000×.

## 8. Validação de aninhamento TPCx

`06_tpcx_nested_validation.json`.

- **Tuplas comparadas:** `ST000` e `ST001`, com (estação, sensor, `event_ts`, `event_id`, valor, SHA do *padding*).
- **Resultado:** **NESTED_SCALE = PASS** em S1, S2 e S3.
- **Também conferidos:**
  - regra de timestamp (`BASE_MS + passo × 1 000`, intervalo de 1 s);
  - nomes `sensor_000…002`;
  - *padding* de 900 B em todos os eventos.

## 9. Geração TSBS

- **Gerador:** oficial `tsbs_generate_data` @ `8323e59c`, `--use-case=cpu-only --seed=20261117`, 36 h, 600 s.
  Só `--scale` muda.
- **Ambiente:** contêiner descartável `golang:1.22.5` (`--rm`), sem Cassandra. Uma instalação Go falhou por erro
  transitório de rede do `sum.golang.org`; adicionei novas tentativas sem desligar a verificação de *checksum*.
- **Adaptador de tipo:** `series_bigint → series_double`, com a mesma regra de `tsbs_v1/freeze.py::adapt_types`.

| escala | hosts | células | bytes brutos (gz bruto + gz double) | tempo |
|---|---|---|---|---|
| S1 | 400 | 864 000 | 12,8 MB | 120 s |
| S2 | 4 000 | 8 640 000 | 128,1 MB | 77 s |
| S3 | 40 000 | 86 400 000 | 1 282,3 MB | 585 s |

**Verificado em cada escala:**
- hosts e as 10 métricas;
- 216 instantes e intervalo único de 600 s;
- horizonte igual ao S0;
- 2 160 células por host;
- só linhas `series_double`.

## 10. Validação de aninhamento TSBS — **FAIL**

`08_tsbs_nested_validation.json`.

- **Tags iguais:** as *tags* de `host_0…host_39` são idênticas em todas as escalas.
- **Valores diferentes:**

| escala | tuplas (host_0…39) idênticas ao S0 | primeiro instante | instantes divergentes |
|---|---|---|---|
| S1 | 4,74% | idêntico | 215 de 216 |
| S2 | 4,59% | idêntico | 215 de 216 |
| S3 | 4,72% | idêntico | 215 de 216 |

**Causa, confirmada no código oficial copiado no Step 2:**
- `CPUOnlySimulator.Next` chama `TickAll` em **todos** os hosts a cada época;
- as distribuições usam o `math/rand` **global** (`devops/cpu.go`).

Acrescentar hosts muda os sorteios que `host_0…host_39` recebem a partir da 2ª época. Só a época inicial coincide,
porque os 40 primeiros hosts são criados primeiro. É uma **propriedade do gerador upstream** e não foi corrigida aqui:
corrigir exigiria mudar o gerador ou escolher outro eixo de escala.

Consequência: pelo critério do Step 3, o TSBS fica **BLOCKED_FOR_STEP4**. O S0R mostra que o pipeline em si está
correto, pois reproduz o S0 congelado byte a byte.

## 11. Armazenamento bruto

`09_dataset_storage_summary.csv` contém **arquivos de dataset bruto, não armazenamento Cassandra**.

| benchmark | bytes/registro | bytes/célula | linearidade bytes × lógico (S1/S2/S3) |
|---|---|---|---|
| IoT (CSV) | 34,7 | 17,36 | −0,09% / −0,08% / −0,08% |
| TPCx (gzip; ~977 B/evento não comprimido) | 33,1–33,4 | — | +0,84% / +0,29% / +0,47% |
| TSBS (2 × gzip) | 148–151 | 14,8–15,1 | −1,52% / −1,68% / −1,57% |

O diagnóstico de linearidade é só diagnóstico (`RAW_DATA_SCALE_PROJECTION_ONLY`). **V20/V60 não foram derivados.**
A projeção de capacidade está em `14_preliminary_capacity_projection.csv` e `15_capacity_summary.md`, ambas marcadas
`CAPACITY_ESTIMATE_ONLY / NOT_CASSANDRA_MEASURED_STORAGE`. Todas as escalas ficam como **SAFE** com o disco atual,
mesmo na faixa alta de RF3. Manter S1–S3 dos três benchmarks carregados ao mesmo tempo pediria ~246 GB livres, e há
392 GB.

## 12. Consistência entre escalas

`10_cross_scale_validation.csv`: todas as contagens conferem com o esperado (`count_match = true` nas 12 linhas).

| | S1 | S2 | S3 |
|---|---|---|---|
| IoT | PASS | PASS | PASS |
| TPCx | PASS | PASS | PASS (500 estações) |
| TSBS | FAILED_SCALE (aninhamento) | FAILED_SCALE (aninhamento) | FAILED_SCALE (aninhamento) |

## 13. Compatibilidade das consultas

**IoT**
- As 229 instâncias do Step 2 **não** foram regeneradas.
- Todos os dispositivos referenciados (`d_0…d_8`, inclusive os operandos de Q12) existem em toda escala, e o horizonte
  original inteiro está presente: **PASS**.
- Metadados de Q1:
  - `Q1_PRIMARY_SET` = 20 instâncias, **inclui `Q1_I00`** (o conjunto principal);
  - `Q1_NONEMPTY_DIAGNOSTIC_SET` = 19 instâncias, sem I00.
- `Q1_I00` continua registrado sem alteração de parâmetros (ponto anterior ao primeiro dado).

**TPCx**
- As mesmas 120 sondas.
- Em cada escala, a contagem extraída do arquivo é **igual à do oráculo independente** para todas as sondas.
- A cardinalidade cresce **exatamente** na razão das estações (1×, 10×, 100×, 250×): o predicado de leitura cobre
  todas as estações do sensor. Esse crescimento é **esperado** e não muda a semântica da consulta: **PASS**.

**TSBS**
- As 96 instâncias congeladas (`data/query_instances.json`) continuam executáveis: hosts presentes e janelas dentro do
  horizonte, **PASS**.
- 60 instâncias são de subconjunto de hosts e 36 são de "todos os hosts" (`double-groupby-*`, `high-cpu-all`,
  `lastpoint`, `groupby-orderby-limit`), cujo trabalho cresce com `--scale` por definição.
- O gerador oficial de consultas continua sendo só evidência e não foi ativado.
- Ressalva: compatibilidade de parâmetros não é a mesma coisa que respostas iguais. Como os valores de `host_0…39`
  mudam, as respostas das consultas de subconjunto também mudam entre escalas.

## 14. Integridade dos artefatos protegidos

`11` antes e `12` depois, sobre 1 021 arquivos:
- Stage 3–6 (`frozen_design`, DDL);
- código do Stage 7/8 V3;
- `v3_unified/prebenchmark` (HBench, `FROZEN.sha256`) e pré-registros;
- resultados históricos.

**Resultado: idênticos.** Nenhum contêiner Cassandra foi criado ou iniciado. Nenhuma saída de latência foi produzida.

## 15. Limitações

- **TSBS sem aninhamento:** o gerador oficial não permite aumentar hosts preservando os dados dos hosts existentes.
- **TPCx S3:** limitado a 500 estações, então a razão S3/S0 é 250×, não 1 000×.
- **Tempos de geração:** são metadados operacionais. Os do TSBS incluem `go install` dentro do contêiner, que varia
  com a rede.
- **Tamanhos:** são de arquivos brutos (CSV ou gzip), não de armazenamento Cassandra. As faixas de capacidade são
  multiplicadores de planejamento, não previsões.
- **IoT ainda não validado no IoTDB:** a validação semântica contra o SQL do IoTDB continua pendente
  (`requires_upstream_semantic_validation`).

## 16. Prontidão para o Step 4

| benchmark | status | motivo |
|---|---|---|
| IoT-Benchmark | **READY_FOR_STEP4** | S1–S3 gerados, aninhamento PASS, consultas PASS, contrato PASS, artefatos intactos |
| TPCx-IoT | **READY_FOR_STEP4** | idem (S3 = 500 estações, ajuste executável registrado) |
| TSBS cpu-only | **BLOCKED_FOR_STEP4** | NESTED_SCALE = FAIL em S1–S3: valores de `host_0…host_39` mudam com `--scale` (RNG global do gerador oficial) |

**Opções para destravar o TSBS.** Exigem decisão sua e não foram executadas:
- **(a)** aceitar uma variante "não aninhada": cada escala é um dataset independente com a mesma distribuição. O
  critério "só a cardinalidade muda" passa a valer em distribuição, não por entidade;
- **(b)** escalar o **horizonte** em vez dos hosts, se o gerador preservar o prefixo temporal. Isso mudaria o eixo
  definido no Step 2;
- **(c)** usar um gerador derivado com RNG por host, o que mudaria a fidelidade upstream.
