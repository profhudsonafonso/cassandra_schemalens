# STEP 6 de 8 — Calibração empírica do armazenamento RF3 e viabilidade de V20/V60

> Branch `experiment/scales-tsdb-stepwise`; checkpoint local `3ab8a50` (Steps 1–5, sem push). Campanha
> FROZEN_SELECTION_ROBUSTNESS: calibração de **armazenamento**. Nenhum benchmark de latência, nenhuma seleção,
> HBench/Stage 7–8/ativação/especificações/planos intocados (hashes idênticos, §2).
> Ambiente: **SINGLE_HOST_MULTI_CONTAINER** — os 3 nós dividem um único SSD, CPU e memória.

## 1. Objetivo

Medir o crescimento físico real das implantações V3 congeladas (universo completo: IoT 3 + REF, TPCx 9 + baseline lógico,
TSBS 24 + series_bigint) de S0 a S3 no cluster RF3 do Step 5; validar ou rejeitar as extrapolações lineares dos Steps 4/5;
identificar não linearidades, compressão e pressão de partição; avaliar V20/V60; e dimensionar o Step 7.

**Resultado de cobertura:** as **39 implantações × 4 escalas = 156 calibrações**, todas **PASS**, com leitura exaustiva
(contagem + digest do conteúdo) e consultas a oráculo independente em **todas** as escalas, inclusive S3.

## 2. Integridade dos Steps 1–5

- **Checkpoint git** `3ab8a50` (local, sem push; `main` intocado): 497 arquivos revisados (código, testes, relatórios, manifests,
  evidência). Excluídos: datasets (`scales_benchmarks_data/`), volumes, outboxes TPCx e os dois `raw_latencies.csv` do IoT
  (~45 MB cada; SHA-256 nos `BENCHMARK_OUTPUTS_SHA256.json`). Varredura sem segredos nem dados pessoais.
- **Hashes protegidos** (`manifests/PROTECTED_HASHES_{BEFORE,AFTER}.json`): TS0–TS8, M1–M5, ativação Stage 3, CandidateSpecs,
  QueryPlans, WritePlans, Stage 7/8 V3, Pareto, HBench, DDL, saídas históricas e toda a evidência dos Steps 1–5 (13 categorias,
  1 521 arquivos) → **idênticos** antes e depois.
- **Incidente histórico** (`manifests/STEP06_PROVENANCE_REPORT.json`): o `DISK_PREFLIGHT.json` do Step 4, sobrescrito no início do
  Step 5, **não é recuperável** — não há cópia nem hash do original (nunca commitado; manifests do Step 4 não cobrem `preflight/`).
  Nada foi reconstruído; o registro do Step 5 foi preservado; o arquivo commitado é rotulado como o snapshot do início do Step 5.
- **Teste histórico do Step 1**: o teste original (estado Docker ao vivo) continua falhando porque os contêineres da campanha
  existem por autorização; ele **não** foi ocultado nem pulado. O novo `test_h01` revalida a asserção contra o snapshot mais próximo
  (Step 2 BEFORE, 35 min depois da auditoria; todos os contêineres anteriores a ela): `REVALIDATED_FROM_NEAREST_SUBSEQUENT_SNAPSHOT`
  (`correctness/HISTORICAL_ASSERTIONS.json`). Asserção histórica ≠ asserção sobre o ambiente atual.
- **Datasets** (`correctness/DATASET_INTEGRITY.json`): todos os manifests SHA-256 (IoT 542/5 402/54 002 arquivos; TPCx S0–S3; TSBS
  S0-N/S1-N/S2-N/S3 master pelo manifest do Step 4), contagens, inventário de entidades, aninhamento (Steps 3/4) e compatibilidade
  das consultas → **PASS**. TSBS: **só** as subpopulações aninhadas derivadas do master; shards de 40 hosts provados iguais
  (multiconjunto de linhas) a S0-N, S1-N e S2-N (`manifests/TSBS_SHARDS.json`).

## 3. Correção de nomenclatura DSR/DStR

`analysis/METRIC_DEFINITIONS.json`, `analysis/TERMINOLOGY_CORRECTION.md`. **DSR = Design-Space Reduction = 1 − |HBench|/|H|**
(IoT 0,667; TPCx 0,778; TSBS 0,792). **DStR = Decision Stability Rate** (fração de critérios de decisão pré-declarados inalterados).
O que o Step 5 publicou como "DSR = 1,00" é **DStR**. Arquivos históricos preservados; nenhum resultado alterado. O Step 6 não
calcula DStR (não há latência).

## 4. Hardware e disco

`preflight/HARDWARE_PREFLIGHT.json`, `DISK_PREFLIGHT*.json`, `DISK_GATE_LOG.jsonl`.

- 24 CPUs lógicas (i7-13700 híbrido), 62 GB RAM. Política do Step 5 preservada: nós 0–3 / 4–7 / 12–15, 6 GB, heap 2 GB.
- Cliente: 4 processos carregadores nas CPUs 8–11 (S0–S2). Em **S3**, por **decisão sua**, 10 processos (8–11 + E-cores 16–21,
  separados das CPUs do Cassandra); monitor nas CPUs 22–23.
- Disco: **um único filesystem** (`/dev/nvme0n1p2`, 1 005,9 GB) contém datasets, raiz Docker, os 3 volumes, commitlogs,
  temporários e saídas — contado **uma vez**. Reserva = max(20 GiB, 20%) = **201,2 GB**.
  - Livre no início: ~389 GB (≈ 188 GB acima da reserva, em linha com o Step 5).
  - Livre no fim: **254,5 GB** (53,3 GB acima da reserva), com **126,4 GB** em 159 keyspaces do Step 6 ainda retidas.
- Preflight de disco antes de cada escala e gate com o **pico incremental projetado** antes de cada carga (projeção ×2 de folga
  de compactação + 24 GiB de commitlog + 2%). Monitor a cada 15 s (disco, memória cgroup, OOM, heap/GC a cada 60 s); nenhum
  `SKIPPED_CAPACITY` real.
- **Limpeza:** autorizada por você "se necessário", não foi necessária. Plano pronto em `manifests/CLEANUP_PLAN.json`
  (159 keyspaces `sl_s6_*`, 126,4 GB; execução só com o SHA-256 do plano).

## 5. Cluster RF3

`preflight/CLUSTER_PREFLIGHT.json` (verificação própria do Step 6; a do Step 5 não foi chamada porque grava evidência do Step 5):
3 nós UN em todas as visões, um cluster, acordo de schema, 16 tokens por nó, driver descobre 3 hosts, keyspace de teste NTS dc1:3
com 3 réplicas distintas, LOCAL_QUORUM no perfil padrão → **PASS**. Todas as keyspaces de calibração foram criadas pelo código
congelado e reescritas para NTS `dc1:3` (registros `KEYSPACE_REWRITES.jsonl`). Réplicas fisicamente iguais: diferença máxima por
nó em S3 de 0,02% (IoT), 0,22% (TPCx) e 0,07% (TSBS).

## 6. Escalas efetivamente carregadas

| benchmark | S0 | S1 | S2 | S3 |
|---|---|---|---|---|
| IoT (4 implantações físicas) | PASS | PASS | PASS | PASS |
| TPCx (10) | PASS | PASS | PASS | PASS (500 estações) |
| TSBS (25) | PASS | PASS | PASS | PASS (S3-N = master, 40 000 hosts) |

**Carregador** (`loader6.py`): executa **sem alteração** os materializadores, WritePlans e mapeamentos de linha congelados, em
unidades limitadas (IoT: 1 dispositivo; TSBS: 1 shard de 40 hosts lido pelo `load_cpu_dataset` congelado; TPCx: 10 passos). Um
proxy de sessão troca o `execute` síncrono por `execute_async` concorrente com retry idempotente.
- A única tabela entre hosts (`ts5_global_max_minute`) é fundida exatamente (máximo dos máximos) e escrita uma vez.
- O outbox SQLite do TPCx (ledger local de segurança contra queda, que não é gravado no Cassandra) não é usado.
- **Equivalência provada offline** (`correctness/LOADER_EQUIVALENCE.json`): 78/78 (39 implantações × S0, S1) com contagens e digests
  idênticos à materialização congelada de uma só vez. O lado TPCx prova também arquivo do Step 3 = gerador congelado.

**Validação** (`validate6.py`):
- **Exaustiva em todas as escalas:** varredura por faixas de token a LOCAL_QUORUM. Contagem e digest multiconjunto de cada tabela
  física iguais aos escritos, ou seja, sem registro faltante, duplicado ou alterado e com o número esperado de tabelas.
- **Oráculo amostrado:**
  - IoT: as 229 instâncias, contra o oráculo de origem em d_0–d_8. Validação interna; o IoT continua
    `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`.
  - TPCx: 12 sondas na marca d'água do seed e 12 na final, contra o oráculo fechado.
  - TSBS: as 60 instâncias de hosts do shard 0, pelas rotas V3 ou pela baseline, contra o `Oracle` independente; cobre rotas de
    rollup (TS5) e dimensão (TS6). As 36 instâncias de roster completo não são reatadas em escala.
- Agregados TS5/TS6 também cobertos pelo digest exaustivo.

**Tentativas que falharam** (mantidas, com `RUN_CORRECTION.json`, keyspaces parciais preservadas, nunca usadas):
1. IoT S2 `R3H_934e5af2474c`: aborto falso do monitor. A regra antiga (uso do `docker stats`, que inclui page cache) disparou com
   anon 2,6 GB, heap 0,93/2 GB e oom = 0.
2. TPCx S2 `h_119222012d4e`: `prepare()` estourou o timeout durante uma pausa de ~83–90 s dos três nós (§13).
3. TSBS S3 `H_4c07db3d50ba`: `ReadTimeout` numa leitura de metadados durante pausa semelhante.

Cada uma gerou uma **emenda declarada e recongelada** (`config/calibration_config.json → amendments`, `manifests/superseded/`):
memória por cgroup anon + eventos OOM; retry de `prepare`, metadados, varreduras e oráculo; paralelismo de S3; S3 exaustivo. As
referências e as previsões do primeiro congelamento foram verificadas iguais em cada recongelamento.

## 7. Armazenamento IoT (RF3, bytes alocados agregados; por nó = ÷3)

| escala | universo (4) | REF (`iot_reference_table`) | B/célula REF | maior (TS0 `R3H_934e5af2474c`) |
|---|---|---|---|---|
| S0 | 5,7 MB | 1,20 MB | 22,3 | 2,11 MB |
| S1 | 54 MB | 11,1 MB | 20,5 | 20,4 MB |
| S2 | 537 MB | 110,3 MB | 20,4 | 202,3 MB |
| S3 | **5,39 GB** | **1 110,8 MB** | 20,6 | **2 021,7 MB** |

TS2-U (`R3H_38939db96444`) tem o mesmo tamanho da REF (1 109,9 MB em S3; mesma forma larga). TS0 ≈ 1,82× REF.

## 8. Armazenamento TPCx

| escala | universo (10), após ingestão | após seed (130 passos) | REF baseline lógico | B/evento REF | maior (`h_a9983e2318a9`) |
|---|---|---|---|---|---|
| S0 | 11 MB | — | 0,70 MB | 185 | 1,4 MB |
| S1 | 78 MB | — | 4,87 MB | 129 | 9,8 MB |
| S2 | 744 MB | — | 45,5 MB | 120 | 93,5 MB |
| S3 | **1,85 GB** | 392 MB | **113,1 MB** | 120 | **232,4 MB** |

130 passos de seed + 500 dinâmicos, 3 sensores, padding 900 B preservados. Manutenção completa de todas as tabelas, sem projeção
parcial. **Limite do gerador**: S3 = 500 estações (945 000 eventos). Implantações com duas tabelas ≈ 2,04× REF. O padding congelado
é `'x' × 900`, altamente compressível (taxa LZ4 ≈ 0,042), então bytes/evento subestimam fortemente cargas com payload real (§12).

## 9. Armazenamento TSBS

| escala | universo (25) | REF `series_bigint` | B/célula REF | menor (`H_4c07db3d50ba`) | maior (`H_670b292f8a09`) |
|---|---|---|---|---|---|
| S0-N | 106 MB | 3,85 MB | 44,5 | 2,9 MB | 5,6 MB |
| S1-N | 1,01 GB | 40,4 MB | 46,7 | 28,8 MB | 52,7 MB |
| S2-N | 10,2 GB | 408,5 MB | 47,3 | 294,4 MB | 532,4 MB |
| S3-N | **103,4 GB** | **4 196,8 MB** | 48,6 | **2 987,0 MB** | **5 377,0 MB** |

Maior ≈ 1,28× REF. Carga de S3: 15,3 h de escrita (46,5 mil escritas/s, 10 processos), ~17 h com gates e validação.

## 10. Projeção versus medição

`analysis/STORAGE_PREDICTION_ERROR.csv`. As previsões são as do Step 5, congeladas antes de qualquer resultado: S0 RF3 medido
(`du -sb`) × fator linear. Erro relativo mediano, medido em bytes alocados (com base aparente entre parênteses):

| benchmark | S1 | S2 | S3 |
|---|---|---|---|
| IoT | −4,7% (−5,4%) | −4,9% (−5,1%) | **−4,6%** (−4,6%) |
| TPCx | −12,1% (−14,7%) | −15,8% (−16,0%) | **−16,5%** (−16,6%) |
| TSBS | −3,9% (−4,7%) | −2,6% (−2,7%) | **−1,3%** (−1,3%) |

A projeção linear do Step 5 é **conservadora** (superestima) para os três. No TPCx o erro maior vem do overhead fixo por SSTable,
que é amortizado em escala; em S0 o erro de bytes alocados (+22,7%) é efeito de blocos de 4 KB em arquivos minúsculos.

**Crescimento** (`analysis/STORAGE_GROWTH.csv`, limiar pré-declarado ±10% em bytes por unidade lógica):
- S1→S2 e S2→S3: **APPROXIMATELY_LINEAR** para as 39 implantações. Variação de bytes/unidade: IoT −1,0% a +0,7%; TPCx −6,6%
  a +2,5%; TSBS +0,5% a +2,7%.
- S0→S1: INSUFFICIENT_EVIDENCE no IoT, no TPCx e em 2 implantações TSBS (S0 dominado por overhead fixo).
- No TSBS o custo por célula sobe levemente (44,5 → 48,6 B/célula na REF, cerca de +2% por década de escala), sem efeito material.
  Extrapolar além de S3 continua sendo extrapolação; usar ±5% de incerteza por década.

**Ranking de armazenamento** (`analysis/STORAGE_RANK_CHANGES.csv`, materialidade pré-declarada de 2%): **nenhum
STORAGE_CROSSOVER material**. Todas as inversões de ordem são quase-empates abaixo de 2% entre esquemas fisicamente quase
idênticos, por exemplo REF × TS2-U no IoT (1 110,8 × 1 109,9 MB). Ranking só de armazenamento: não é ranking de desempenho e
nunca é usado para mudar o HBench.

## 11. Crescimento de partições

`analysis/PARTITION_GROWTH.csv`.
- **IoT e TSBS:** sem pressão de partição em nenhuma escala (todas < 10 MB).
- **TPCx em S3: há pressão de partição.**
  - `ts3_sensor_3600s` (partição por sensor e balde de 1 h; o horizonte de 630 s cai inteiro num balde) chega a **322 MB por
    partição** nas três implantações que a usam.
  - A tabela do baseline lógico chega a **269 MB** (média de 102 MB).
  - As duas passam da recomendação usual de ~100 MB do Cassandra. `ts3_sensor_60s` fica em 30 MB.
- A pressão cresce linearmente com o número de estações, porque o horizonte temporal é fixo. É uma propriedade das especificações
  congeladas e não foi corrigida aqui.

## 12. Compactação e compressão

`analysis/COMPRESSION_DIAGNOSTICS.csv`.
- Compactação normal (STCS) **ligada**; nenhuma compactação maior forçada. A medição é feita após o gate estável: flush em todos os
  nós e duas verificações seguidas com 0 tarefas pendentes e 0 ativas. O gate leva cerca de 35–68 s em S3.
- Compressão padrão LZ4 com chunk de 16 KB. Razão estável entre escalas: IoT ≈ 0,40–0,50; TSBS 0,26–0,52 (varia por tabela);
  TPCx ≈ 0,042 (padding constante).
- Bytes alocados ≈ aparentes (razão 1,000–1,002). Snapshots: 0 bytes (nenhum DROP foi executado).
- **Pico transitório de disco** (`analysis/PEAK_DISK_USAGE.csv`): até **25,1 GB** incrementais ao carregar uma implantação TSBS S3
  de 5,4 GB finais (commitlog + flush + compactação, nos 3 nós). Pico/final ≈ 6× em S3, maior em cargas pequenas porque o
  commitlog domina.

## 13. Limites de memória

`analysis/LOAD_OPERATIONAL_METRICS.csv`, `monitor.csv` de cada carga.
- **Heap:** pico de ~1,60 GB de 2 GB por nó, sem pressão de heap.
- **Memória anônima do contêiner:** ≤ 2,7 GB de 6 GB. **0 eventos OOM**.
- **Cliente:** ≤ 309 MB por processo carregador; MemAvailable do host nunca abaixo de 45 GB.
- **Limitação encontrada: swap.** Os contêineres podem usar swap (padrão do Docker, `memory-swap` = 2× a memória) e o host tem
  `vm.swappiness=60`.
  - Com o cgroup no limite (cache de arquivos), o kernel manda páginas do heap JVM para o swap: ~0,5 GB por nó, ~18 mil page faults
    maiores.
  - Resultado: pausas de **60–90 s** dos três nós ao mesmo tempo (ex.: `ParNew GC in 83264ms`), durante TPCx S2/S3; em TSBS S3, até
    5,3 s.
  - O armazenamento não é afetado; só tempo e timeouts, absorvidos por retries (TSBS S3: 24 WriteTimeout + 18 WriteFailure).
  - Nenhuma configuração do cluster ou do host foi alterada. **Isso inviabiliza medições de latência confiáveis no Step 7 sem
    desligar o swap dos contêineres** (`--memory-swap` igual a `--memory`), mudança que exige sua autorização.

## 14. Viabilidade de V20/V60

`analysis/V20_V60_FEASIBILITY.csv`, `analysis/V20_V60_INFRASTRUCTURE_OPTIONS.md`.
- **Definição:** ocupação por nó = bytes alocados da keyspace de **referência** no nó ÷ capacidade declarada do volume de dados do
  nó. Com RF3, cada nó guarda uma réplica completa.
- **Requisito de comparação:** o mesmo dataset lógico para todas as implantações, e o **maior** deployment também tem de caber com
  folga de compactação, commitlog e reserva do volume.

| cenário | V20 | V60 |
|---|---|---|
| **A** — SSD compartilhado, sem limite (volume = 1 006 GB) | **inviável**: ~201 GB de REF por nó (~5,8 M hosts TSBS, 4,9 M dispositivos IoT) — fora do contrato e do SSD | **inviável** |
| **B** — 3 volumes com quota no host (só no papel, `SHARED_HOST_QUOTA_LIMITED_STORAGE_EXPERIMENT`) | Q = utilizável/3: 17,8 GB hoje, ~60 GB se as keyspaces do Step 6 forem limpas. Exige 86 mil dispositivos / 47 mil estações / 102 mil hosts com Q = 17,8 GB → **fora do contrato** (TPCx: `BLOCKED_GENERATOR_LIMIT`) | **inviável** (maior deployment não cabe) |
| **C** — hosts/discos independentes (hipotéticos) | IoT, TSBS: estruturalmente possível, mas exige 1,2–4,9 M dispositivos ou 1,4–5,7 M hosts para 250 GB–1 TB por nó → `BLOCKED_SCALE_CONTRACT`. TPCx: `BLOCKED_GENERATOR_LIMIT` e o maior deployment (2,05× REF) não cabe | **inviável** para os três: com V60 a referência já ocupa 60%, e o maior deployment (1,28–2,05× REF) com 100% de folga STCS passa de 80% do volume |

Com os datasets máximos permitidos pelo contrato, a REF ocupa por nó 0,37 GB (IoT S3), 0,04 GB (TPCx S3) e 1,40 GB (TSBS S3). V20
só seria "atingido" em volumes de 1,9 / 0,2 / 7,0 GB, onde o commitlog (8 GiB) já não cabe: não é cenário representativo. A
ocupação máxima viável hoje (sem limite de gerador) é de 0,22–0,35% do SSD no cenário A. **Nenhuma ocupação V20/V60 foi atingida
nem medida**; inviabilidade é um achado de capacidade.

## 15. Infraestrutura adicional necessária

- **Para o Step 7 nas escalas do contrato (S0–S3)**, nenhum disco adicional, carregando **uma implantação por vez**.
  - O pico por implantação vai de ~26 GB (IoT/TPCx S3) a ~37 GB (TSBS S3), commitlog incluído.
  - O universo TSBS S3 retido inteiro exige ~135 GB, o que cabe se as keyspaces do Step 6 forem limpas (≈ 180 GB utilizáveis).
- **Para V20** seriam necessários datasets 2,5–540× maiores que S3 (conforme benchmark e cenário), ou seja, nova geração (fora do contrato; exige autorização) e,
  no TPCx, mudar o gerador ou o horizonte (não autorizado).
  - Com hosts independentes de 250 GB a 1 TB por nó, V20 é estruturalmente atingível para IoT e TSBS.
- **V60 não é atingível** sem mudar o universo de comparação ou a política de compactação, mudanças que não são permitidas.
- **Recomendado antes de medir latência:** swap desligado nos contêineres (§13); hosts físicos independentes para qualquer afirmação
  de isolamento de rede, disco ou falha.

## 16. Limitações e bloqueios

- Host único: os 3 nós e o carregador compartilham SSD, page cache e memória. Os tempos de carga não são medidas de desempenho.
- Swap dos contêineres causa pausas longas (§13); configuração preservada, sem autorização para mudar.
- Paralelismo do carregador em S3 (10 processos) difere de S0–S2 (4). As linhas escritas são idênticas (equivalência provada) e a
  medição segue a mesma regra; a decisão foi sua e está registrada em `manifests/USER_DECISIONS.json`.
- TSBS: 36 instâncias de roster completo fora da amostra do oráculo em escala (a cobertura vem do digest exaustivo).
- IoT: `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION` mantido.
- O padding do TPCx comprime de modo irreal (§8).
- Pressão de partição TPCx em S3 (§11).
- V20/V60: inviáveis no contrato atual (§14).
- O teste ao vivo do Step 1 continua falhando por estado atual autorizado (§2).
- **Testes:** Step 6 **17/17** (11 unitários + 1 histórico + 5 de **integração** sobre evidência real do cluster); Steps 1–5 66/67
  (a falha é o teste ao vivo do Step 1 acima).

## 17. Recomendação para o Step 7

1. Medir uma implantação por vez, com o universo completo, nas escalas S1–S3 do contrato (todas cabem no disco atual). Antes disso,
   decidir sobre a limpeza das keyspaces do Step 6 (plano pronto, 126 GB).
2. Desligar o swap dos contêineres antes de qualquer latência (§13), mediante sua autorização.
3. Orçar o tempo: carga TSBS S3 ~15 h de escrita por universo (~17 h com gates e validação), mais as janelas de latência do protocolo, que não são estimadas aqui.
4. Tratar o TPCx S3 sabendo da pressão de partição (`ts3_sensor_3600s` com 322 MB).
5. V20/V60 fora do Step 7 nas condições atuais.

### Resposta direta

**Qual é o volume de dados e quanto espaço precisamos efetivamente para executar cada benchmark nas próximas medições?**

Medido (RF3, bytes alocados somados nos 3 nós; por nó = ÷3), universo completo de cada benchmark:

| benchmark | S1 | S2 | S3 | maior implantação S3 | pico por implantação S3 (uma por vez) | universo S3 retido |
|---|---|---|---|---|---|---|
| IoT (54 M células em S3) | 54 MB | 0,54 GB | **5,4 GB** | 2,0 GB | ~30 GB | ~33 GB |
| TPCx (945 mil eventos em S3) | 78 MB | 0,74 GB | **1,85 GB** | 0,23 GB | ~26 GB | ~28 GB |
| TSBS (86,4 M células em S3) | 1,0 GB | 10,2 GB | **103,4 GB** | 5,4 GB | ~37 GB | ~135 GB |

Os picos incluem até 24 GiB de commitlog nos três nós e 100% de folga de compactação da maior implantação; são estimativas
baseadas nos valores medidos. O pico incremental realmente observado foi de até 25,1 GB (TSBS S3).

Hoje há **53 GB utilizáveis** acima da reserva com as keyspaces do Step 6 retidas, e ~180 GB se elas forem limpas. Portanto:
- todas as escalas do contrato cabem uma implantação por vez;
- os três universos S3 juntos (~196 GB) **não** cabem nem após a limpeza.

Além de S3 (V20/V60), os volumes necessários estão fora do contrato de escala e do gerador TPCx (§14).
