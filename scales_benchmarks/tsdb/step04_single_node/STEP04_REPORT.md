# SCALES_BENCHMARKS — Step 4 de 8: recuperação TSBS aninhada, corretude e nova linha de base S0 (1 nó, RF1)

> Branch `experiment/scales-tsdb-stepwise` @ `d1f08478` (nada commitado neste passo).
>
> **Não feito, por escopo:**
> - nenhum cluster de 3 nós;
> - nenhum RF3;
> - nenhuma medição de S1–S3;
> - nenhum HBench novo;
> - nenhuma decisão sobre V20/V60.
>
> **Entrada:** `./run_step04.sh recovery|preflight|correctness|freeze|benchmark|analyze|status [--benchmark …]`.
> Cada comando verifica seus *gates*.
>
> **Testes:** 14/14 do Step 4; 54/54 somando os Steps 1–4.

## 1. Objetivo

Medir uma nova linha de base S0 controlada (Cassandra 4.1.12, 1 nó, RF1) com os projetos físicos congelados do
SchemaLens V3, na campanha `FROZEN_SELECTION_ROBUSTNESS`. Antes disso, recuperar uma população TSBS aninhada e validar
a corretude. As únicas mudanças experimentais até aqui são:
- mais instâncias de parâmetros dentro das mesmas classes;
- datasets maiores preparados offline;
- a população TSBS aninhada.

## 2. Recuperação TSBS a partir da população-mestra (4A)

O gerador oficial usa um RNG global, então execuções independentes com `--scale` diferente não preservam os hosts
(Step 3). A saída **oficial** S3 já gerada passou a ser a população-mestra:
- 40 000 hosts, `cpu-only`, 36 h, 600 s, semente 20261117, commit `8323e59c`;
- SHA no `recovery/TSBS_MASTER_MANIFEST.json`.

Os subconjuntos S0-N / S1-N / S2-N são os primeiros 40 / 400 / 4 000 hosts **pelo identificador numérico**
(`host_<n>`, não pela ordem lexicográfica). Cada linha é copiada byte a byte, na ordem da mestra, e o arquivo `double`
é produzido pelo mesmo adaptador congelado. S3-N é a própria mestra.

Classificação: **`OFFICIAL_GENERATOR_DERIVED_NESTED_SUBSETS`**. Os conjuntos menores **não** são execuções nativas
de `tsbs_generate_data --scale=N`.

## 3. Validação do aninhamento

`recovery/TSBS_NESTED_VALIDATION.json` e `recovery/TSBS_NESTED_COUNTS.csv`. A tupla é (host, timestamp, métrica,
valor, *tags*), comparada por *hash* sequencial em *streaming*, com RAM proporcional só ao número de hosts.

| conjunto | hosts | células | S(k) ⊂ S(k+1) |
|---|---:|---:|---|
| S0-N | 40 | 86 400 | igual a S1-N restrito aos hosts 0–39 |
| S1-N | 400 | 864 000 | igual a S2-N restrito |
| S2-N | 4 000 | 8 640 000 | igual a S3-N restrito |
| S3-N | 40 000 | 86 400 000 | — |

- **Inventário:** identificadores contíguos 0…N−1, um único conjunto de *tags* por host, 2 160 células por host.
- **Resultado:** **NESTED_RECOVERY = PASS**.
- **S0-HISTORICAL × S0-NESTED:** os **valores** diferem e as *tags* são iguais. Os dois ficam separados: o S0
  histórico continua em `tsbs/v2_protocolo_v1/data/`, sem alteração.

**Compatibilidade das consultas** (`recovery/TSBS_QUERY_COMPATIBILITY.json`): **PASS**.
- Os 16 *templates* e as 96 chaves foram preservados; o gerador oficial de consultas não foi ativado.
- As 60 instâncias de subconjunto de hosts são válidas em todas as escalas.
- As 36 instâncias "todos os hosts" têm o rol religado ao inventário do dataset corrente (40 / 400 / 4 000 / 40 000)
  por `tsbs_instances.bind_instances`. Não sobra lista fixa escondida.

## 4. Capacidade de armazenamento e disco disponível

`preflight/DISK_PREFLIGHT.json`: há **um único sistema de arquivos físico**, `/dev/nvme0n1p2` em `/`. Nele estão:
- datasets;
- `DockerRootDir` (`/var/snap/docker/common/var-lib-docker`);
- volumes Cassandra e commitlog (volume anônimo da imagem, sem *bind mounts*);
- `/tmp`;
- saídas.

Caminhos diferentes nesse SSD não somam capacidade.

- **Espaço:** 1 005,9 GB no total e ~390,7 GB livres ao final; reserva = max(20 GiB, 20%) = 201,2 GB, ou seja,
  ~189 GB utilizáveis acima da reserva.
- **Gates de disco:** o *gate* rodou antes de cada carga de deployment e de cada repetição (`*disk_checks.jsonl`), e
  nenhum abortou.
- **Contêineres de outro projeto:** `schemalens-rubis-cassandra` e `schemalens_tpcx_cassandra` estavam em laço de
  reinício (~220 reinícios, sem *cpuset*). Foram **parados** (sem remoção) por sua decisão, antes da campanha
  (`manifests/FOREIGN_CONTAINERS.json`). Eles **não** foram reiniciados; para reiniciar:
  `docker start schemalens-rubis-cassandra schemalens_tpcx_cassandra`.

## 5. Corretude (4B)

`correctness/CORRECTNESS_GATE.json`: **IoT PASS, TPCx PASS, TSBS PASS**. Todos os resultados estão em
`correctness/QUERY_CORRECTNESS.csv`.

| benchmark | verificações | escopo | falhas |
|---|---:|---|---:|
| IoT | 1 374 = 229 instâncias × 6 deployments, **Cassandra ao vivo** | contra o oráculo interno (`source_oracle`) | 0 |
| TPCx | 1 080 = 9 rotas × 120 sondas, execução física offline | contra o oráculo independente | 0 |
| TPCx | baseline lógico (120) | `DEFERRED_TO_RUNTIME_CHECK` | — |
| TSBS | 2 400 = 25 rotas V3 × 96 instâncias em S0-NESTED | contra o oráculo independente (recalculado em S0-NESTED, não em S0-HISTORICAL) | 0 |
| TSBS | baseline `series_bigint` (96) | `DEFERRED_TO_RUNTIME_CHECK` | — |

**Detalhes por benchmark:**
- **IoT:** `Q1_I00` continua na carga principal (resultado vazio, como sempre).
- **TPCx:** o executor offline do Stage 5 não aceita o plano do baseline lógico (`KeyError('partition_key')`). É
  limitação da **ferramenta**, não erro de resposta; os registros foram preservados em
  `correctness/tool_limitation_tpcx_baseline/`.
- **TSBS:** as rotas condicionais TS5/TS6 foram usadas 224 vezes, **todas** na coorte alinhada, sem nenhuma guarda
  violada. O *fallback* para TS0 foi preservado.

Na medição, **toda** resposta cronometrada (inclusive dos baselines) foi comparada ao oráculo. Uma divergência teria
abortado a janela e não ocorreu nenhuma. Nenhuma resposta incorreta entrou nas comparações.

## 6. Validação upstream do IoT

**`BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`** (`correctness/UPSTREAM_FIDELITY_STATUS.json`). O upstream congelado
(`iot-benchmark 62e0dc10`) compila o cliente IoTDB 2.0 contra `iotdb-session 2.0.11-260701-SNAPSHOT`, que não está
mais publicado (HTTP 404). Também não há imagem IoTDB local e o módulo nunca foi compilado. Reproduzir o SQL exigiria
trocar por uma versão 2.0.x lançada (desvio declarado), além de uma ponte JSON→Query. Por sua decisão, ficou
registrado como bloqueado. A comparação Cassandra × `source_oracle` é evidência **interna** e **não** é validação
upstream.

## 7. Protocolo único RF1

`manifests/PROTOCOL_FREEZE.json` foi congelado **antes** de qualquer latência do Step 4, com o SHA dos *harnesses*.
O comando `benchmark` aborta se algum *harness* tiver mudado depois do congelamento.

- **Imagem:** `cassandra@sha256:25f6a4d5…` (4.1.12), contêiner dedicado (cpuset 0–3, 6 GB, *heap* 2 GB), 1 nó,
  `SimpleStrategy` RF = 1.
- **Consistência:** **LOCAL_QUORUM** em leituras e escritas, no perfil padrão do *driver*. Com RF1 exige 1 réplica.
  As medições V2/V3 usaram o padrão do *driver*, **LOCAL_ONE**. Funcionalmente equivalente com RF1, mas é uma diferença
  de protocolo declarada.
- **Execução:**
  - 5 repetições com reinício a frio e *gate* de *flush*;
  - guarda de isolamento/compactação;
  - ordem semeada e contrabalançada;
  - réplicas A/A;
  - *bootstrap* pareado (B = 2 000) e IC 95%.
- **IoT:** protocolo v1 **sem ajuste**: 10 aquecimentos + 60 rodadas **por instância** (≈ 96 000 execuções por
  repetição, ~9 min). Decidido antes de observar latências.
- **TSBS:** desvio declarado V2/V3 mantido (2 + 12 rodadas).
- **TPCx:** *workload* congelado intacto, com um *keyspace* novo por (repetição, variante, tentativa).
- **Isolamento de estado:**
  - IoT e TSBS são somente leitura sobre o S0 carregado uma vez;
  - no TPCx cada execução parte de um *keyspace* recém-semeado.

## 8. Inventários

| benchmark | dataset | deployments medidos (identidades dos manifests congelados) |
|---|---|---|
| IoT | S0 (54 000 células) | 3 viáveis V3 (TS2-U = HBench, TS0, TS2-D) + 2 referências (original, Q8 otimizada; mesmo *keyspace*) + A/A de TS2-U |
| TPCx | S0 (3 780 eventos/execução) | 9 viáveis V3 (HBench = 2) + baseline lógico + 2 réplicas A/A |
| TSBS | **S0-NESTED** (86 400 células) | 24 viáveis V3 (HBench = 5) + `series_bigint` + A/A do rank 1 |
| TSBS (sensibilidade) | **S0-HISTORICAL** | conjunto pré-declarado: 5 HBench + `series_bigint` + A/A, em execução separada |

As variantes com TS4 do IoT (V2) não são viáveis na V3 e não foram medidas.

## 9. Resultados de desempenho

`analysis/PERFORMANCE_SUMMARY.csv` e `analysis/METHOD_METRICS.json`. Em nenhum caso houve erro ou *timeout*, e todas
as repetições passaram na primeira tentativa.

### IoT

Métrica de decisão: **média uniforme por classe**, isto é, a média das 12 médias de classe.

| deployment | média uniforme (ms) | IC 95% | média *pooled* (diagnóstico) | p99 |
|---|---:|---|---:|---:|
| TS2-U (HBench V3) | **4,206** | 4,190–4,222 | 3,820 | 17,2 |
| TS2-U A/A | 4,212 | 4,196–4,228 | 3,819 | 17,4 |
| referência Q8 otimizada | 4,203 | 4,187–4,220 | 3,815 | 17,3 |
| referência original | 5,058 | 5,040–5,077 | 4,708 | 18,3 |
| TS0 | 5,493 | 5,475–5,511 | 5,021 | 20,6 |
| TS2-D | 6,720 | 6,705–6,737 | 6,124 | 20,7 |

- **Universo:** 3 deployments viáveis.
- **Métricas:** Top-1 estrito **sim**, regret **0**, Top-3 sim, *near-best* 5% sim, retenção de Pareto (leitura ×
  armazenamento × carga) 0,5, τ = 1,0, DSR 67%.
- **Contra as referências:** TS2-U fica 0,832× da referência original (mais rápido) e empata com a Q8 otimizada
  (mesma DDL).
- **Q1 com / sem I00:** 0,383 / 0,386 ms (sensibilidade desprezível).
- **Pesos:** Q5 tem 9 instâncias contra 20 nas outras classes, mas o peso de cada classe é 1/12
  (`analysis/IOT_CLASS_WEIGHTING.csv`).

### TPCx

Leitura durante a ingestão.

| deployment | leitura (ms) | IC 95% | ingestão (eventos/s) |
|---|---:|---|---:|
| TS0+TS3-3600 (**HBench V3 rank 2**) | **2,789** | 2,721–2,857 | 244 |
| baseline lógico | 2,803 | 2,720–2,898 | 384 |
| TS1-60+TS3-3600 | 2,900 | 2,833–2,965 | 240 |
| TS1-3600+TS3-3600 | 2,931 | 2,862–3,002 | 243 |
| os demais com TS3 | 3,10–3,18 | | ~242 |
| TS0 (**HBench V3 rank 1**) | 4,909 | 4,744–5,082 | 375 |
| TS1-3600 / TS1-60 | 4,80 / 5,08 | | ~377 |

- **Universo:** 9 deployments. 5 empatam com o melhor.
- **Métricas:** regret **0** (o melhor medido está no HBench), Top-3 sim, Top-1 por desempate **não** (o rank 1 é TS0),
  retenção de Pareto 0,5, τ = −0,17, DSR 78%.
- **Custo de escrita:** a projeção TS3 duplica as escritas e reduz a ingestão em ~36%.

### TSBS (S0-NESTED)

| | natural (decisão) | alinhada |
|---|---|---|
| melhor medido | TS0+TS5hh, 72,9 ms (**fora** do HBench) | TS0+TS5gm+TS5hh+TS6, 48,1 ms (**no** HBench) |
| piso A/A | 7,6% | 5,6% |
| empatados com o melhor | 20 de 24 | 7 de 24 |
| Top-1 (ruído) / Top-3 | sim / sim | sim / sim |
| regret | 2,2% | 0 |
| retenção de Pareto | 0,33 | 0,60 |
| τ (diagnóstico) | 0,32 | 0,41 |
| rank 1 / TSBS original | 0,527× (mais rápido) | 0,369× |

DSR = 79% (5 de 24).

## 10. Controles A/A e incerteza

| | piso A/A |
|---|---|
| IoT | 0,62% (V2: 2,15%) |
| TPCx | 11,6% (dominado pelo par TS0, 4,91 contra 4,57 ms) |
| TSBS natural / alinhada | 7,6% / 5,6% |

Os contêineres estranhos ficaram parados durante toda a campanha. Nenhuma janela foi descartada pela guarda de
isolamento.

**Sensibilidade de população TSBS** (`analysis/TSBS_POPULATION_SENSITIVITY.csv`, execução separada):
- os deployments SchemaLens ficam 4–9% mais rápidos em S0-NESTED, enquanto o baseline (1,03× natural) e a réplica A/A
  (0,998×) quase não mudam;
- τ entre as populações: 0,6 (natural) e 1,0 (alinhada).

As diferenças estão na ordem do piso A/A e as duas medições são **sessões diferentes**, então não podem ser
atribuídas só à população.

## 11. Armazenamento Cassandra medido

`analysis/S0_MEASURED_STORAGE.csv` traz, por deployment:
- bytes vivos e totais (`tablestats`);
- bytes físicos (`du` do diretório do *keyspace*, no mesmo instante, após *flush* e fim das compactações);
- tabelas, partições, SSTables e commitlog.

| benchmark | deployments | físico S0 (soma) | por unidade lógica |
|---|---:|---:|---|
| IoT | 6 (5 *keyspaces*) | 2,65 MB | ~7 B/célula por deployment de tabela larga, ~13 B no TS0 |
| TPCx | 12 (média por execução) | 3,32 MB após a ingestão | ~49–99 kB **após a semente** e ~179–372 kB **após a ingestão** por *keyspace* (os dois pontos foram registrados) |
| TSBS | 26 | 35,98 MB | ~11–21 B/célula por deployment |

O commitlog medido foi de 64 MB por nó.

## 12. Projeções de capacidade atualizadas

`preflight/CAPACITY_PROJECTION_RF1_RF3.csv` e `preflight/CAPACITY_SUMMARY_PT.md` foram **recalibrados** com o S0
medido no Step 4. Também há `analysis/SCALE_STORAGE_PROJECTION.csv` por deployment. Todos os valores são
**estimativas / extrapolações lineares**, não medições.

- **Pico:** estado estável + folga de compactação de 1× o maior *keyspace* + commitlog de até 8 GiB por nó + ~2% de
  saídas.
- **Fontes:** distinguem bytes gzip e não comprimidos (por exemplo, TPCx S3 com 31,4 MB comprimidos e 924 MB
  serializados). Nenhuma projeção usa gzip como preditor.

**Quanto espaço livre seria necessário para S1, S2 e S3 num cluster futuro de 3 nós com RF3?**

Cada linha considera o universo inteiro de deployments do benchmark carregado ao mesmo tempo, como os *harnesses*
fazem.

| benchmark | escala | Cassandra estável (1 réplica) | RF3 agregado | por nó (hosts físicos independentes) | pico num único host Docker (3 nós no mesmo SSD) | falta hoje |
|---|---|---:|---:|---:|---:|---:|
| IoT | S1 | 0,03 GB | 0,08 GB | 8,6 GB | 25,9 GB | 0 |
| IoT | S2 | 0,27 GB | 0,80 GB | 8,9 GB | 26,8 GB | 0 |
| IoT | S3 | 2,65 GB | 7,96 GB | 12,0 GB | 36,0 GB | 0 |
| TPCx | S1 | 0,17 GB | 0,50 GB | 8,8 GB | 26,3 GB | 0 |
| TPCx | S2 | 1,66 GB | 4,97 GB | 10,5 GB | 31,4 GB | 0 |
| TPCx | S3 (500 est.) | 4,14 GB | 12,43 GB | 13,3 GB | 39,9 GB | 0 |
| TSBS | S1 | 0,36 GB | 1,08 GB | 9,0 GB | 26,9 GB | 0 |
| TSBS | S2 | 3,60 GB | 10,79 GB | 12,4 GB | 37,3 GB | 0 |
| TSBS | S3 | 35,98 GB | 107,93 GB | 47,1 GB | 141,3 GB | 0 |

Sobre as colunas:
- **"Por nó"** = pico de um nó: réplica completa + compactação + commitlog. Num host físico independente, some a esse
  valor a reserva desse host.
- **"Pico num único host Docker":** os três nós disputam o mesmo SSD, então o requisito é 3× o pico.
- **Cada escala isolada** cabe no disco atual: ~189 GB utilizáveis acima da reserva.
- **Os três S3 juntos** no mesmo host (~217 GB de pico, com o commitlog contado em cada benchmark) **não caberiam**.
  Seria preciso rodar um benchmark por vez ou liberar ~30 GB a mais.

## 13. Integridade dos artefatos protegidos

`manifests/PROTECTED_HASHES_BEFORE.json` = `PROTECTED_HASHES_AFTER.json`, com **idênticos = sim**, sobre:
- TS0–TS8 / M1–M5 e matrizes de ativação;
- CandidateSpecs, QueryPlans, WritePlans e DDL;
- Stage 7/8 V3, Pareto e HBench;
- resultados históricos.

O *hash* inicial também é igual ao fim do Step 3. Nenhum resultado histórico foi sobrescrito: todas as saídas do
Step 4 são caminhos novos.

Ajuste de teste: os testes "nenhum contêiner Cassandra iniciado" dos Steps 2 e 3 comparavam o estado **atual** de
Docker. Como o Step 4 legitimamente cria contêineres, eles passaram a verificar o *snapshot* gravado no fim do
respectivo passo. A garantia continua a mesma para aqueles passos.

## 14. Limitações e bloqueios

- **IoT upstream:** `BLOCKED_UPSTREAM_SEMANTIC_VALIDATION`; a corretude IoT é interna.
- **Baselines:** os baselines TPCx e TSBS só têm verificação em tempo de execução (cada resposta ao vivo foi
  comparada ao oráculo).
- **Consistência:** LOCAL_QUORUM (Step 4) contra LOCAL_ONE (V2/V3). Com RF1 é equivalente em réplicas, mas é uma
  diferença declarada de protocolo.
- **Pisos A/A:** no TPCx (11,6%) e no TSBS natural (7,6%) muitas diferenças ficam dentro do ruído.
- **Projeções:** são lineares por unidade lógica. Não modelam o crescimento não linear de compactação, o *overhead* de
  partições grandes nem o tráfego de replicação. Com RF3 a escrita também muda.
- **Contêineres de outro projeto:** foram parados e continuam parados.
- **TSBS:** os subconjuntos aninhados são derivados de uma execução oficial, não execuções nativas por escala.

## 15. Prontidão para o Step 5

| benchmark | 4A | 4B | 4C | status |
|---|---|---|---|---|
| IoT | n/a | PASS (interno; upstream BLOCKED) | medido | pronto, com a ressalva upstream |
| TPCx | n/a | PASS | medido | pronto |
| TSBS | PASS (aninhado) | PASS | medido (S0-NESTED + sensibilidade S0-HISTORICAL) | pronto |

Todos os *gates* obrigatórios do Step 4 passaram. A única pendência é o bloqueio upstream do IoT, que foi aceito.
Aguardo autorização explícita para o Step 5.
