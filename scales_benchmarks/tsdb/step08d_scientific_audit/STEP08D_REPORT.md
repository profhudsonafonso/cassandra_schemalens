# STEP 8D — Auditoria científica baseada no código e revisão da publicação

> **Offline.** Nenhum contêiner Cassandra iniciado, nenhum benchmark executado, nenhuma medição ausente estimada.
> **Sem alterações:** a metodologia congelada (ativação, CandidateSpecs, QueryPlans, WritePlans, DDL, Stage 7/8, HBench) e os
> artefatos históricos dos Steps 1–8.
> **Onde está:** tudo do 8D está em `scales_benchmarks/tsdb/step08d_scientific_audit/`.
> **Commit de referência:** `c6a2c32bd073ab9ac26dd772b4847a612975c8a1`, igual ao HEAD local. A árvore estava limpa, exceto por
> este diretório.

## 0. Integridade e reprodutibilidade (Tarefa A)

- **Guarda de integridade** (`integrity/integrity8d.py`):
  - `before` grava `manifests/HASHES_BEFORE_8D.json` e se recusa a sobrescrevê-lo;
  - `check` recalcula e compara sem gravar;
  - `after` grava `HASHES_AFTER_8D.json` e sai com código 1 se algo mudou.
- **O que é protegido:** as 8 categorias metodológicas do Step 2, mais todos os arquivos das pastas dos Steps 1–8. Cada manifesto
  registra o HEAD, o `git status`, os arquivos rastreados e os não rastreados.
- **Exclusões explícitas:** outboxes do TPCx (cujos hashes estão no manifesto do Step 7), `_views`, caches e auxiliares do LaTeX.
- **Resultado:** AFTER **idêntico** ao BEFORE.
- **Verificação histórica independente:** os 7.329 arquivos do manifesto do Step 8 foram recalculados, e **7.329 conferem**.
- **Jobs de reconstrução reutilizados:** cada um dos 156 jobs foi associado às impressões digitais do dataset, da DDL, dos
  materializadores e da implementação; os **156 são REUSE_VALID** (`integrity/RECONSTRUCTION_JOB_FINGERPRINTS.csv`). Nenhum job
  caro foi regenerado em silêncio.
- **Entrypoint:** `run_step08d.sh` (audit | uniqueness | uniq-tables | derived | publication | test | all).
  - `all` faz `check` antes e `after` depois, e falha se as entradas protegidas mudarem.
  - Ele **nunca** chama o `all` do Step 8, que reescreveria artefatos históricos.

## 1. Defeitos de código confirmados

| # | onde | defeito | impacto numérico |
|---|---|---|---|
| D1 | `step08 explain8.py` | o TSBS registra `database_size_ratio_MEASURED_STEP6 = 10.0`, que é a razão lógica de hosts | sim: a razão medida é 9,24–10,50 (corrigida) |
| D2 | `step08 explain8.py` | `'x10 hosts'`/`'fixed'` num campo de "requisições CQL medidas" | sim: CQL medido 8,89–10,00 (roster completo) e 1,00 (subconjunto) |
| D3 | `step08 explain8.py` | `(hi or 0)` substituiria um valor ausente por zero | não ocorreu |
| D4 | `step08 partition8.parse_ddl` | o mapa de tipos é contaminado por `PRIMARY KEY`/`CLUSTERING ORDER` (`event_id → asc`) | nenhum: os tamanhos usam o tipo Python; afeta o mapa em 64 tabelas TPCx |
| D5 | `step08 CaptureSession` | mutações que não são INSERT seriam ignoradas em silêncio | não ocorreu: 0 encontradas |
| D6 | `step08 RECONSTRUCTION_VALIDATION` | validação circular (mutações emitidas = mutações emitidas) | nenhum após a auditoria (Tarefa B) |
| D7 | `step08 partition8.job` | reutilização de jobs só pela existência do arquivo | nenhum: 156 REUSE_VALID |
| D8 | `step08 run_step08.sh all` e teste `e08` | sem snapshots antes/depois; o teste lia uma comparação gravada | substituído pela guarda 8D |
| D9 | `step08 pareto8.main` | uma fronteira com tolerância vazia viraria `UNAVAILABLE` e dividiria por zero | latente, não ocorreu |

## 2. Riscos potenciais que exigem validação

- **Unicidade em TSBS S3:** não auditada (barreira de recursos: cerca de 23 CPU-h, ≤ 8 workers, cerca de 3 h). S0–S2 e IoT/TPCx S3
  têm 0 repetições.
- **ICs e pisos A/A:** omitem a variância entre repetições. A sensibilidade hierárquica alarga os ICs **1,6–6,7×**. O piso do TPCx
  S0 vai de 11,5% para 28,6%.
- **Veredito de empate:** sem correção de multiplicidade e com o efeito de seleção do vencedor.
- **Objetivo de escrita do IoT/TSBS:** tempo operacional do carregador, muito ruidoso (ε de 39–44%).
- **Resultados numéricos do E5:** ausentes do repositório (só código e testes).
- **Diferenças RF1/RF3:** sem controle RF1 de 3 nós, elas misturam replicação, consistência e sessão.

## 3. Correções numéricas verificadas (`PUBLICATION_CORRECTIONS.csv`, 20 entradas)

- **Armazenamento IoT S0→S3:** a cardinalidade lógica cresce exatamente **×1000**. O armazenamento **medido** cresce **×921,6–956,5**
  em bytes alocados e **×992,7–997,7** em SSTables vivas. "Armazenamento × 1000" estava errado como medida.
- **TPCx S0→S1:**
  - o armazenamento medido cresce ×6,95–7,42, contra ×10 lógico;
  - as requisições CQL por leitura crescem ×10 **só nos 3 desenhos por série** (latência ×6,39–7,37);
  - nas outras 7 implantações (incluindo o baseline) ficam em ×1 (latência ×2,34–2,71);
  - "o fan-out por estação explica o TPCx" vale **apenas** para esses 3 desenhos.
- **TSBS S0→S1:**
  - armazenamento medido ×9,24–10,50 por implantação;
  - os 12 templates de roster completo crescem ×7,98–10,68 em latência (CQL ×8,89–10,00);
  - os 20 de subconjunto fixo crescem ×0,93–1,12 (CQL ×1,00).
- **Regret do rank 1 analítico** (nova métrica; o regret histórico é o empírico do HBench):

  | cenário | S0 | S1 |
  |---|---|---|
  | TPCx | **71,4%** | **377,1%** |
  | TSBS natural | 2,9% | 1,2% |
  | TSBS alinhada | 2,9% | 0,5% |
  | IoT | 0 | 0 |

- **IoT, origem do ganho:** a Q8 responde por **99,5–102,3%** da diferença entre o HBench #1 e `BASELINE_ORIGINAL` (3000 linhas
  consumidas contra 1 por consulta). Sem a Q8, a razão é 0,999–1,005; contra o baseline com o plano Q8 otimizado, 0,994–1,001.
- **TPCx contra o baseline externo** (paired bootstrap recalculado com as funções e a semente originais):

  | comparação | S0 | S1 |
  |---|---|---|
  | HBench rank 1 / baseline lógico | **1,81× mais lento** | **4,82× mais lento** |
  | melhor medido / baseline lógico | — | 1,009 (empate) |
  | HBench #2 / baseline lógico | empate | empate |

  O baseline também ingere mais rápido.
- **Publicação:**
  - as estatísticas de partição agora cobrem S0–S3, com p95, desvio-padrão, p99 e CV;
  - armazenamento por nó e desequilíbrio entre réplicas aparecem para **todas** as implantações e escalas.

## 4. Resultados históricos inalterados

- **Reprodução exata:** o pipeline estatístico original, reexecutado sobre os dados brutos com a semente 20261124, reproduz
  **566 de 566** grandezas (pontos, ICs, pisos A/A, conjuntos de empate, melhor medido, regret, top-1/top-3, perto do melhor,
  Pareto, tau, DSR). O pareamento está correto: 1 observação por célula e 0 ausências.
- **Pareto:** a fronteira estrita é igual à do Step 7. O diagnóstico com tolerância é igual ao do Step 8 (k = 1), e k = 0 reproduz
  o estrito.
- **Partições:** as estatísticas do Step 8A estão **corretas**, com 0 chaves primárias completas repetidas fora da tabela global em
  131 replays (456.621.192 mutações). Linhas do Step 8A = linhas vivas distintas em 311 de 311 casos; 0 tipos divergentes; bytes
  lógicos iguais pelo tipo declarado.
- **Escopo das métricas:** DSR, DStR, inclusão estrita do melhor, inclusão no ruído, perto do melhor e o regret empírico do
  HBench ficam com os valores históricos. O universo é verificado contra a lista congelada; baselines e A/A ficam fora; a ordem
  do HBench segue o desempate dentro do conjunto selecionado.
- **Crescimento:** as classes históricas permanecem. Nenhuma das 291 transições fica sobre o limiar 1,5 ou muda de classe com
  limiares de 1,1 a 2.

## 5. Afirmações científicas sem sustentação (`REVISED_SCIENTIFIC_CLAIMS.csv`, 14 afirmações)

- "Seguir o rank 1 analítico dá desempenho próximo do melhor": **não sustentada**; vale só para o IoT.
- "O esquema do HBench IoT é mais rápido que o de referência": **não sustentada**; o efeito é do caminho de acesso da Q8.
- "A retenção zero de Pareto no TSBS natural é ruído": **não sustentada**. A leitura difere 1,2% (dentro do piso), mas o
  armazenamento difere 8,1% e a carga 14,9%.
- "Partições grandes do TPCx degradam a latência em S2/S3": **não medida**.
- "V60 é inviável no Cassandra": **não sustentada** fora das condições declaradas.
- "SchemaLens seleciona melhor que NoSE ou Chen/QPG": **não avaliada**.
- **Qualificações:**
  - o empate é **prático** (relativo ao A/A), não equivalência formal;
  - DStR = 1 inclui critérios **persistentemente falsos**;
  - o tau histórico é do **componente de desempate**, não do ranking completo do seletor;
  - a regra de tolerância foi registrada antes do diagnóstico, mas **depois** da campanha.

## 6. Limitações remanescentes

- TPCx S2 (falha) e TPCx S3 / TSBS S2-N / S3-N (bloqueados) **sem desempenho**; a campanha original continua **parcial**.
- O efeito em latência das partições acima de 100 MiB não foi medido.
- Host e SSD únicos.
- População fixa de dispositivos no IoT.
- Bytes comprimidos exatos por partição: **UNAVAILABLE**.
- Unicidade do TSBS S3 não verificada.
- ICs históricos sem variância entre repetições.
- E5 sem resultados locais.

## 7. Experimentos que exigem autorização separada

1. Auditoria de unicidade do TSBS S3: cerca de 23 CPU-h, ≤ 8 workers, cerca de 3 h, sem Cassandra.
2. TPCX_COMPACTION_AWARE_PROTOCOL_V2 em S2 (≈50–60 h) e S3 (≈180–280 h).
3. TSBS S2-N com protocolo reduzido validado prospectivamente.
4. Controle RF1 de 3 nós e hosts físicos independentes.
5. Avaliação comparativa contra NoSE ou Chen/QPG.

## Entregas

| tarefa | arquivos |
|---|---|
| A | `integrity/integrity8d.py`, `HISTORICAL_HASH_VERIFICATION.csv`, `RECONSTRUCTION_JOB_FINGERPRINTS.csv`, `manifests/HASHES_{BEFORE,AFTER}_8D.json` |
| B | `uniqueness/PRIMARY_KEY_UNIQUENESS_AUDIT.csv`, `MUTATION_VS_LIVE_ROWS.csv`, `VALUE_SIZE_AUDIT.csv`, `PARTITION_RECONSTRUCTION_VALIDITY.md`, `jobs/` (131) |
| C | `scalability/SCALABILITY_DECOMPOSITION_REVISED.csv` (119 linhas: implantação e template separados) |
| D | `preservation/PRESERVATION_COMPLEMENTARY.csv`, `ANALYTICAL_RANK1_REGRET.csv`, `TPCX_S1_CASE.csv`, `SELECTOR_ORDER_TAU.csv`, `METRIC_DEFINITIONS.md`, `SELECTOR_RANKING_PROVENANCE.md` |
| E | `statistics/STATISTICAL_AUDIT.md`, `BOOTSTRAP_REPRODUCTION.csv`, `AA_NOISE_FLOOR_AUDIT.csv`, `STATISTICAL_UNIT_INVENTORY.csv`, `HIERARCHICAL_SENSITIVITY.csv` |
| F | `pareto/PARETO_PROPERTIES_AUDIT.md`, `PARETO_CASE_STUDY.csv`, `PARETO_SENSITIVITY_REVISED.csv`, `EPS_DOMINANCE_CYCLES.csv` |
| G | `partition/PARTITION_GROWTH_SENSITIVITY.csv`, `REPLICA_STORAGE_BALANCE.csv` (máx. 5,4%), `GROWTH_RULE_BOUNDARY_AUDIT.csv` |
| H | `q8/Q8_PLAN_COMPARISON.csv`, `Q8_EXPLANATION.md`, `Q8_CONTRIBUTION.csv`, `BASELINE_COMPARISON.csv` |
| I | `publication/schemalens_tsdb_revised_{EN,PT}.tex` + `_standalone.pdf` (14 páginas cada, uma fonte numérica `NUMBERS_8D.json`), `build_pub8d.py`, `prose8d.json`, `figures/` |
| J | `tests/test_step08d.py` (**22/22**), `tests/TEST_RESULTS.txt` (Steps 2–8: todos passam; Step 1: 11/12, a falha histórica conhecida do estado ao vivo) |
| final | `PUBLICATION_CORRECTIONS.csv`, `REVISED_SCIENTIFIC_CLAIMS.csv`, `ARTIFACT_PROVENANCE.csv`, este relatório |
