# STEP 5 de 8 — Cluster Cassandra de três nós, RF3, benchmark S0 controlado

> Branch `experiment/scales-tsdb-stepwise` (HEAD `d1f08478`), trabalho não commitado preservado. Campanha
> FROZEN_SELECTION_ROBUSTNESS: nenhuma medição deste Step retroalimenta ativação, especificações, planos, Stage 7/8 ou HBench.
> Ambiente classificado como **SINGLE_HOST_MULTI_CONTAINER**: experimento Cassandra multi-nó **lógico**, não evidência de
> independência de rede, de armazenamento ou de isolamento de falhas de hardware.

## 1. Objetivo

Medir a robustez das seleções congeladas (HBench V3) quando o mesmo S0 é executado num cluster de 3 nós com
NetworkTopologyStrategy `dc1:3` e LOCAL_QUORUM, mantendo o protocolo do Step 4; medir fisicamente o armazenamento RF3 por nó e
agregado; e recalibrar a projeção de capacidade RF3 para S1–S3. A comparação principal (3 nós RF3 × 1 nó RF1) **confunde
topologia e replicação**: este Step não isola os dois efeitos individualmente.

## 2. Estado inicial e preservação

- Git: HEAD `d1f08478…`, ` M .gitignore`, `?? scales_benchmarks/`; nada foi resetado, limpo ou descartado; `main` intocado.
- Snapshot protegido antes/depois (`manifests/PROTECTED_HASHES_{BEFORE,AFTER}.json`): 8 categorias metodológicas do Step 2 + todos
  os arquivos das pastas dos Steps 1–4 (1 408 arquivos). **Idêntico** antes × depois.
- **Incidente registrado** (`manifests/STEP04_EVIDENCE_INCIDENT.json`): a primeira versão de `preflight5.py` reutilizou
  `preflight.disk()` do Step 4, que grava `step04_single_node/preflight/DISK_PREFLIGHT.json`; esse arquivo (snapshot de disco,
  sem medição nem gate) foi reescrito com o estado de disco do início do Step 5. Corrigido (`disk_roles()` não grava fora do
  Step 5). O snapshot BEFORE foi tirado depois do incidente.

## 3. Preflight de hardware (5A)

`preflight/HARDWARE_PREFLIGHT.json` — i7-13700 híbrido: 24 CPUs lógicas (P-cores 0–15 com HT, E-cores 16–23), 62 GB RAM
(~52 GB disponíveis). Política `STEP4_EQUIVALENT_PER_NODE`:

| recurso | n1 | n2 | n3 | cliente | monitor/oráculo/análise |
|---|---|---|---|---|---|
| CPUs | 0–3 | 4–7 | 12–15 | 8–11 (igual ao Step 4) | 16–23 (telemetria fixada em 22–23) |
| memória / heap | 6 GB / 2 GB (NEW 400M) | idem | idem | — | — |

Agregado: 12 CPUs lógicas, 18 GB, 6 GB de heap. `resource_overlap`: nenhum compartilhamento de CPU lógica nem de núcleo físico
entre nós, cliente e monitor. Nenhum recurso reduzido. Carga estranha em execução: `imdb_mongodb_alt` (não parado; sem
autorização). `schemalens-rubis-cassandra` e `schemalens_tpcx_cassandra` permaneceram parados e não foram reiniciados.

## 4. Preflight de disco (5A)

`preflight/DISK_PREFLIGHT.json` — **uma única capacidade física** (`/dev/nvme0n1p2`) contém dados, raiz Docker, os três volumes
nomeados, commitlogs, `/tmp` e saídas: os volumes **não** dão capacidade independente. Livre ~364 GiB; reserva
max(20 GiB, 20%) = 187 GiB. Pico estimado de S0 RF3: ~26 GB → PASS. O preflight foi repetido antes do deployment e antes do 5D;
o harness repete o gate de disco antes de cada carga/repetição; a telemetria verifica o disco a cada 15 s e grava
`manifests/ABORT_DISK.flag` se `livre < reserva` (nunca disparou; mínimo observado 388,7 GB livres). Nenhum dado histórico apagado.

## 5. Cluster (5B)

`config/cluster_config.json`, `cluster/cluster_ctl.py`. Mesmo digest `cassandra@sha256:25f6a4d5…` (4.1.12); rede dedicada
`sl_scales_tsdb_rf3_net` (172.31.250.0/24); volumes `sl_scales_tsdb_rf3_n{1,2,3}_data`; `GossipingPropertyFileSnitch`, dc1/rack1;
seed = n1; subida sequencial (n1 63 s, n2 71 s, n3 72 s até saudável). Todos os recursos levam o label `campaign=sl_scales_tsdb_rf3`;
o cleanup é explícito (`run_step05.sh cleanup --confirm`), só remove recursos com esse label e **não foi executado**.

## 6. Validação do cluster

`cluster/CLUSTER_VALIDATION.json` (+ `cluster/raw/*` com `nodetool status/describecluster/info/gossipinfo` de cada nó, e
`CLUSTER_VALIDATION_HISTORY.jsonl` com cada reverificação antes de cada harness): exatamente 3 nós, todos UN na visão de cada nó,
um nome de cluster, dc1, host IDs únicos, acordo de schema, gossip e native transport ativos, native transport alcançável pelo
cliente → **PASS**. Rack único (um host físico, sem diversidade de rack).

## 7. Replicação e consistência

`cluster/REPLICATION_VALIDATION.json`: keyspace de teste dedicado `sl_s5_rf3_check` (NTS dc1:3), 1 000 linhas; `nodetool
getendpoints` em 20 chaves amostradas → sempre **3 réplicas distintas = os 3 nós**; cada nó guarda as 1 000 partições
(36 350 B vivos por nó) → **PASS**.

Driver (`*_adapter_logs/DRIVER_CONFIGURATION.jsonl`, em todas as execuções): contact points = 3 IPs, 3 hosts descobertos (a conexão
é recusada com menos de 3), `TokenAwarePolicy(DCAwareRoundRobinPolicy('dc1'))`, **LOCAL_QUORUM** em leitura e escrita (2 de 3
réplicas; 2+2>3 garante sobreposição leitura/escrita), driver 3.30.1, protocolo v5, pool e concorrência do cliente iguais aos do
Step 4. O CL está no perfil de execução padrão, usado por statements simples, preparados, batch e de suporte. Os `CREATE KEYSPACE`
dos harnesses (SimpleStrategy RF1 no código congelado) foram reescritos em memória para NTS `dc1:3` e registrados
(`KEYSPACE_REWRITES.jsonl`: 5+60+26 no 5D, 5+12+26 no 5C). O `session.default_timeout = 30` do harness TPCx foi mapeado para
`request_timeout` do perfil padrão (efeito idêntico ao Step 4); um setter legado de consistência seria ignorado e registrado (não
ocorreu). Balanço de coordenadores no TSBS (Native-Transport-Requests concluídas): n1 913 k, n2 861 k, n3 961 k.

Smoke de resiliência opcional (`cluster/RESILIENCE_SMOKE.json`, só o keyspace de teste, nenhuma medição de desempenho): n3 parado →
visto DN; escrita e leitura LOCAL_QUORUM com 2 réplicas OK; n3 religado (16,7 s), repair do keyspace de teste, leitura OK → PASS.
O cluster foi reverificado (PASS) antes de qualquer benchmark.

## 8. Adaptador de execução

`cluster_env.py` + `run5.py` executam os harnesses do Step 4 **sem alterá-los**, por patch em memória: start_container → verifica o
cluster (nenhum container criado); restart → reinício a frio declarado dos 3 nós; flush, espera de compactação e flush gate em
**cada** nó (o gate usa o tablestats do próprio nó); tablestats → por nó, agregado (bytes somados sobre réplicas, partições = máx.
por nó); IsolationGuard → um guarda por nó em conexão fixada no nó; armazenamento físico → `du` por nó. O `docker stop` no
`finally` dos harnesses é neutralizado para não derrubar nós.

## 9. Corretude (5C) — reexecutada no cluster

`correctness/CORRECTNESS_GATE.json`, `QUERY_CORRECTNESS.csv`, `ORACLE_COMPARISON.json`: nenhum resultado do Step 4 foi copiado como
evidência RF3.

| benchmark | verificação no cluster RF3 | resultado |
|---|---|---|
| IoT | 229 instâncias × 6 deployments contra o oráculo de origem | 1 374/1 374 PASS |
| TPCx | modo smoke do harness V2 congelado (12 variantes): oráculo em cada leitura durante a ingestão + auditoria material de todas as tabelas físicas (contrato de watermark/visibilidade) | 12/12 `PASS_ALL_RECORDS_ALL_PHYSICAL_TABLES` |
| TSBS | S0-NESTED carregado em RF3: pré-checagem do harness de todas as 96 instâncias × 26 variantes + 1 rodada checada; flush gate 240 tabelas (80 × 3 nós); 0 rotas fallback | PASS |

IoT continua **BLOCKED_UPSTREAM_SEMANTIC_VALIDATION** (`correctness/UPSTREAM_FIDELITY_STATUS.json`). Tentativas falhas
preservadas em `correctness/failed_attempts/` (`ATTEMPTS.json`): TPCx #1 (setter `default_timeout`, antes de criar keyspaces) e
TSBS #1 (0 rodadas → CSV vazio recusado pelo harness, depois de a pré-checagem do oráculo ter passado); os keyspaces `c5c001` da
TSBS #1 foram mantidos (nunca DROP), quiescentes e flushados.

## 10. Protocolo RF3 congelado

`manifests/PROTOCOL_FREEZE.json`, criado **antes** de qualquer latência RF3, herda byte a byte o `PROTOCOL_FREEZE.json` do Step 4
(sha256 registrado): 5 repetições; IoT 10+60, TPCx igual ao Step 4, TSBS 2+12 (desvio declarado desde o V2); mesmas sementes,
contrabalanceamento, ponderação uniforme do IoT, coorte natural como decisória no TSBS, A/A, bootstrap pareado estratificado B=2000.
Diferenças declaradas: topologia/RF, roteamento do driver, reinício a frio de 3 nós, gates por nó, captura por nó, telemetria.
O `run_step05.sh benchmark` recusa executar se o código do adaptador/harness mudou após o congelamento (hash).

Reinício a frio (antes de cada repetição): `nodetool drain` em todos → `docker stop -t 60` dos 3 → n1 → n2+n3 → todos UN em todas as
visões, native transport nos 3, versão de schema única. Duração ~91–96 s. **O page cache do SO não é descartado** (como no Step 4) e
os 3 nós compartilham o page cache do host; heap JVM, caches de chave/linha e memtables são descartados. Compactação normal não foi
desativada.

## 11. Execução (5D)

Um benchmark por vez (IoT → TPCx → TSBS), cada um com telemetria própria.

| benchmark | repetições | guarda de isolamento | flush gate | execuções cronometradas checadas pelo oráculo |
|---|---|---|---|---|
| IoT | 5/5, 1ª tentativa | 5/5 PASS (3 nós) | PASS | 412 200 |
| TPCx | 60 execuções (12 × 5) | 60/60 PASS | PASS | todas (`oracle_ok`) |
| TSBS S0-NESTED | 5/5, 1ª tentativa | 5/5 PASS | PASS (240 tabelas) | todas; 0 fallbacks |

## 12. Resultados de desempenho RF3

`analysis/PERFORMANCE_SUMMARY_RF3.csv` (média, IC 95%, p50/p95/p99, requisições CQL).

- **IoT** (média uniforme sobre 12 classes): TS2-U `R3H_38939db96444` **8,316 ms** (melhor; HBench); TS0 11,470; TS2-D 14,040;
  referências original 10,062 / Q8-otimizada 8,320; A/A 8,278. Rank-1 vs original 0,826 (mais rápido); vs Q8: **empate**.
- **TPCx** (média de leitura sob ingestão): melhor `h_3f1449e05468` **3,669 ms** (HBench rank 2), seguido de h_bdd6bbdce69f 3,752 e
  h_6745757bf865 3,762; HBench rank 1 `h_119222012d4e` 6,095. Ingestão ~230 ev/s nas variantes h_3f/h_bdd/… e ~370 ev/s nas demais
  (mesmo padrão do RF1).
- **TSBS S0-NESTED**: natural — melhor `H_0c3c75e05741` **123,3 ms** (fora do HBench), HBench rank 2 `H_a3de37f3ff0e` 124,7;
  alinhada — melhor `H_86ec1f5bf644` **80,2 ms** (HBench). Rank-1 do HBench vs TSBS original: 0,563 (natural) e 0,371 (alinhada).

## 13. Controles A/A e incerteza

Pisos de ruído A/A (RF1 → RF3): IoT 0,62% → 0,97%; TPCx 11,6% → 15,9%; TSBS natural 7,6% → 4,6%; alinhada 5,6% → 4,4%. Os ICs
bootstrap são intra-campanha (pareados). As razões RF3/RF1 são **entre campanhas** (execuções, horários e deployments diferentes),
**não pareadas**: são razões de estimativas pontuais com os ICs de cada lado em `RF1_RF3_COMPARISON.csv`.

## 14. Comparação RF1 × RF3 — latência e vazão (5E)

`analysis/RF1_RF3_COMPARISON.csv` (todos os deployments; nenhum IC se sobrepõe entre RF1 e RF3):

| benchmark | razão média RF3/RF1 (mediana [mín, máx]) | p95 | p99 | vazão/carga |
|---|---|---|---|---|
| IoT | 1,98 [1,97; 2,09] | 2,36 | 1,98 | — |
| TPCx | 1,28 [1,15; 1,32] | 1,32 | 1,36 | ingestão RF3/RF1 0,965 [0,943; 0,999] |
| TSBS natural | 1,65 [1,58; 1,74] | — | 1,40 | tempo de carga 1,39 [0,99; 1,83] |
| TSBS alinhada | 1,64 [1,59; 1,73] | — | — | — |

O aumento é coerente com LOCAL_QUORUM (2 réplicas por leitura, digest/coordenação entre nós) **e** com 3 JVMs disputando o mesmo
host; o desenho não separa as duas causas.

## 15. Métricas de preservação

`analysis/PRESERVATION_METRICS.json`, `METHOD_METRICS_RF3.json` (universo = deployments V3 completos):

| benchmark | melhor RF1 → RF3 | Top-1 estrito | Top-1 no ruído | Top-3 | near-best 5% | regret RF1 → RF3 | retenção de Pareto | DSR | τ RF1×RF3 |
|---|---|---|---|---|---|---|---|---|---|
| IoT (3) | TS2-U → TS2-U | sim → sim | sim → sim | sim | sim | 0 → 0 | 0,50 → 1,00 | 1,00 | 1,00 |
| TPCx (9) | h_3f14 → h_3f14 | não → não | não → não | sim | sim | 0 → 0 | 0,50 → 0,33 | 1,00 | 0,89 |
| TSBS natural (24) | H_4853 → H_0c3c | não → não | sim → sim | sim | sim | 2,2% → 1,1% | 0,33 → 0,14 | 1,00 | 0,31 |
| TSBS alinhada (24) | H_86ec → H_86ec | não → não | sim → sim | sim | sim | 0 → 0 | 0,60 → 0,57 | 1,00 | 0,84 |

DSR (decision stability rate) = fração dos critérios {Top-1 estrito, Top-1 no ruído, Top-3, near-best 5%} inalterados de RF1 para
RF3. **Todas as decisões do HBench foram preservadas.** τ score×leitura (seletor vs medido): IoT 1,0; TPCx −0,11; TSBS 0,23/0,30.
Em todos os casos o melhor RF1 continua empatado com o melhor RF3.

## 16. Mudanças de rank

`analysis/RANK_CHANGES.csv`. IoT: nenhuma. TPCx: máx. |Δrank| 2 (média 0,44). TSBS alinhada: máx. 5 (média 1,5). TSBS natural:
máx. 21 (média 5,9) — mas 20/24 (RF1) e 21/24 (RF3) deployments estão empatados com o melhor dentro do piso A/A, então a ordem
interna dessa faixa não é informativa (ex.: H_4c07db3d50ba vai de 2º para 23º com 74,4 → 129,6 ms, ~5% acima do melhor RF3).

## 17. Armazenamento medido por nó e agregado

`analysis/STORAGE_PER_NODE.csv` (274 linhas: cada keyspace × nó, `du` após carga+flush+espera de compactação) e
`analysis/STORAGE_AGGREGATE.csv`. As três réplicas ficaram fisicamente idênticas por keyspace (IoT 389 725 B por nó na referência;
TSBS ~1,08–1,10 MB por nó). Razão RF3 agregado / RF1 (Step 4, mesma fase): IoT 2,997–3,007; TPCx 3,000–3,001; TSBS 2,90–3,03
(mediana geral **3,001**). Commitlog: até 8 GiB por nó no pico.

## 18. Projeções de capacidade RF3 atualizadas

`analysis/RF3_SCALE_STORAGE_PROJECTION.csv`, `analysis/RF3_CAPACITY_SUMMARY_PT.md`. Base: agregado RF3 **medido** em S0 × fator
lógico (S1–S3 = **extrapolação**, não medição). Pico em host único = estável + folga de compactação (maior keyspace, 3 réplicas) +
3 commitlogs de 8 GiB + ~2% de saídas. Utilizável acima da reserva agora: **188,7 GB**.

| benchmark | S1 pico | S2 pico | S3 pico | S3 por nó (estável) |
|---|---|---|---|---|
| IoT | 25,9 GB | 26,8 GB | 36,0 GB | 2,65 GB |
| TPCx | 26,3 GB | 31,0 GB | 38,7 GB | 4,15 GB |
| TSBS | 26,9 GB | 37,3 GB | 141,5 GB | 36,0 GB |

Simultâneos: S1 79 GB e S2 95 GB cabem; os três S3 juntos (216 GB) **não** cabem.

## 19. Resposta direta

**Com o armazenamento RF3 agora medido, quais escalas maiores podem ser executadas com segurança no hardware disponível?**

Em disco, todas as escalas S1, S2 e S3 dos três benchmarks podem ser executadas em RF3 neste host **desde que um benchmark e uma
escala por vez**: o maior caso, TSBS S3, tem pico estimado de ~141 GB contra 188,7 GB utilizáveis acima da reserva (margem ~47 GB).
S1 e S2 cabem até com os três benchmarks carregados juntos. Os três S3 simultâneos não cabem. A medição confirmou o fator ≈ 3,0 que a
projeção do Step 4 assumia, então os números de S3 não mudaram materialmente. Ressalvas: S1–S3 são extrapolações lineares; o tempo de
carga e de execução em S3 (latências RF3 1,3–2,1× maiores que RF1, carga TSBS ~1,4×) e a memória (heap de 2 GB por nó; pico
observado 1,27 GB no TSBS S0) não foram medidos em escala e devem ser verificados no primeiro deployment de cada escala, com o
preflight de disco repetido como já implementado.

## 20. Limitações

- Topologia e replicação confundidas; nenhuma conclusão separada sobre cada efeito (o controle de 3 nós RF1 não foi executado:
  exige autorização separada).
- Um único host: rede bridge local, SSD, page cache, barramento de memória e CPU compartilhados; sem isolamento de falhas.
- Comparações RF1 × RF3 entre campanhas, não pareadas.
- Keyspaces de corretude (IoT `sl_s5_iotc_*`, TSBS `c5c001`/`c5c002`, teste `sl_s5_rf3_check`) presentes e quiescentes durante o 5D
  (nunca apagados).
- A sensibilidade à população histórica do TSBS não foi repetida (não autorizada).
- `docker stats` custa ~2 s por amostra; roda nos E-cores 22–23, fora das CPUs dos nós e do cliente. CQL e nodetool somam
  <3 min por benchmark.
- O teste `test_step01_audit` (Step 1, arquivo protegido) falha porque verifica ao vivo que não existe container com "scales" no
  nome. Os containers da campanha RF3 existem agora; o arquivo não foi alterado para não violar o snapshot protegido.

## 21. Estado final e prontidão

Testes: Step 5 **13/13** (7 unitários/estáticos + 6 de **integração** sobre evidência de execuções reais no cluster); Steps 2–4
42/42; Step 1 11/12 (ver §20). Nós parados (`docker stop`) com containers e volumes mantidos; nenhum cleanup executado; nenhum
container estranho reiniciado ou removido. Entrypoint: `run_step05.sh preflight | cluster-up | cluster-verify | correctness | freeze
| benchmark [--benchmark iot|tpcx|tsbs] | analyze | status | cleanup --confirm`. Nenhum Step 6/7 iniciado; nenhum S1/S2/S3, V20 ou
V60 executado; RUBiS não iniciado; nada commitado.
