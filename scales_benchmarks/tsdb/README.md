# SCALES_BENCHMARKS (TSDB): do S0 ao S3

Avaliação do SchemaLens em escalas crescentes (S0 < S1 < S2 < S3) nos três benchmarks de séries temporais: IoT-Benchmark,
TPCx-IoT e TSBS cpu-only. O cluster é Apache Cassandra com 3 nós e RF3.

A pergunta central é a mesma em todos os steps: o HBench, escolhido em S0 antes de qualquer medição, continua contendo
o melhor projeto físico (ou um empatado com ele) quando a escala cresce?

**Resultado final:** `step13_final_full_universe/STEP13_FINAL_REPORT.md`, com 16 células (3 benchmarks × 4 escalas, TSBS
em duas coortes). As tabelas para o artigo estão em `step13_final_full_universe/TABLES_FOR_ARTICLE.md`.

## Ordem dos steps

Cada pasta tem um relatório `STEP*_REPORT.md` e um `manifests/` com os hashes de entrada e saída. Nenhum step altera
artefatos de steps anteriores; isso é conferido por hashes BEFORE/AFTER em cada step.

### Fase 1: uma máquina (A), protocolo exaustivo (Steps 1–8)

| Step | Pasta | O que faz |
|---|---|---|
| 1 | `step01_audit/` | auditoria de consistência e completude dos três benchmarks |
| 2 | `step02_contracts/` | workload congelado enriquecido e contrato de escala |
| 3 | `step03_datasets/` | geração e validação dos datasets S0–S3 (`run_generation.sh`) |
| 4 | `step04_single_node/` | recuperação aninhada do TSBS, corretude e linha de base S0 (1 nó, RF1) |
| 5 | `step05_cluster/` | cluster de 3 nós RF3 e benchmark S0 controlado |
| 6 | `step06_storage_calibration/` | calibração do armazenamento RF3 em S0–S3 e viabilidade de V20/V60 |
| 7 | `step07_performance/` | desempenho RF3 entre escalas: IoT S0–S3, TPCx S0–S1, TSBS S0–S1 |
| 8 | `step08_final_analysis/` | análise científica final, explicabilidade de partições |
| 8D | `step08d_scientific_audit/` | auditoria baseada no código, revisão da publicação e plano do Step 9 (`step09/`) |

O Step 9 foi só planejamento (dentro de `step08d_scientific_audit/step09/`) e não tem pasta própria.

### Fase 2: quatro máquinas, deadline lógico (Steps 10–13)

O TPCx e o TSBS exaustivos em S2/S3 levariam centenas de horas. Por isso, a partir do Step 10, eles usam um protocolo
com **deadline lógico** por consulta (TPCx 10 s, TSBS 60 s), com censura e métricas limitadas (QCR, TR, CML).

As especificações completas, escritas antes de medir, estão em [`methodology_specs/`](methodology_specs/). Os
parâmetros congelados estão nos arquivos `PROTOCOL_*_FREEZE.json` de cada pasta, e cada desvio (D1–D19) está justificado
nos `PROTOCOL_DEVIATIONS.md`.

**Máquinas:** A, B, C e D são quatro servidores com o mesmo ambiente (cápsula de ambiente replicada a partir de A). A
paridade é conferida em `ENV_PARITY_REPORT.md` e `ENV_FINGERPRINT_*.json`.

| Step | Pasta | Máquina | O que faz | Protocolo |
|---|---|---|---|---|
| 10 | `step10_tsbs_deadline/` | A | TSBS S2, subconjunto de 8 variantes; contém o executor congelado `run10.py`, reutilizado nos Steps 12 | TSBS-DL-1.0 |
| 10 | `step10_tsbs_S3_hostC/` | C | TSBS S3, subconjunto, coorte natural | TSBS-DL-1.0 |
| 10 | `step10_tpcx_S2_hostB/` | B | TPCx S2, subconjunto de 6 variantes | TPCX-DL-1.0 |
| 10 | `step10_tpcx_S3_hostD/` | D | TPCx S3, subconjunto | TPCX-DL-1.0 |
| 11 | `step11_unified_analysis/` | A | análise unificada S0–S3 dos Steps 7 e 10 (offline) | — |
| 12 | `step12_tpcx_S2_full_hostB/` | B | TPCx S2, universo completo (9 variantes) | TPCX-DL-1.1 |
| 12 | `step12_tpcx_S3_full_hostD/` | D | TPCx S3, universo completo | TPCX-DL-1.1 |
| 12 | `step12_tpcx_final_report/` | B | relatório final do TPCx S2/S3 | — |
| 12 | `step12_tsbs_S3_preload_bundle/`, `step12_tsbs_S3_preload_hostD/` | A, B, D | pré-carga das variantes TSBS S3 em B e D, importadas por C como snapshots (D15) | — |
| 12 | `step12_tsbs_S3_full_hostC/` | C | TSBS S3, universo completo (24 variantes), duas coortes | TSBS-DL-1.1 |
| 12 | `step12_tsbs_S2_full_hostA/` | A | **interrompido por quedas de energia; nenhum número é usado** (ver o README da pasta) | TSBS-DL-1.1/1.1a |
| 12-E | `step12_tsbs_S2_full_hostD/` | D | TSBS S2, universo completo, refeito em D (D19), com piloto S1 de calibração entre máquinas | TSBS-DL-1.2 |
| 12-E | `step12_tsbs_final_report/` | D | relatório final do TSBS S2/S3, crescimento S2→S3, tabela 6 | — |
| 13 | `step13_final_full_universe/` | D | consolidação final: universo completo em todas as escalas, atualizações do artigo (EN e PT) | — |

## Como reproduzir

Prepare o ambiente na raiz do repositório com `./setup_env.sh`, que cria `.venv` com as versões fixadas.

### Análises (offline, sem Cassandra)

Todas as tabelas e números dos Steps 11 a 13 podem ser recalculados a partir do que está no Git. Rode cada script de
dentro da sua pasta, nesta ordem:

```bash
cd scales_benchmarks/tsdb
PY="$(git rev-parse --show-toplevel)/.venv/bin/python"
(cd step12_tsbs_S2_full_hostD/code   && $PY -B analyze12d.py)      # TSBS S2 (D)   -> ../analysis/
(cd step12_tsbs_S3_full_hostC        && $PY -B analyze12_C.py)     # TSBS S3 (C)   -> analysis/
(cd step12_tpcx_final_report/harness && $PY -B final_tpcx.py)      # TPCx S2/S3    -> ../analysis/
(cd step12_tsbs_final_report/code    && $PY -B final12_tsbs.py)    # TSBS final    -> ../analysis/
(cd step11_unified_analysis/code     && $PY -B build11.py)         # Step 11       -> ../tables/
```

Verificado em 2026-12-15 numa cópia limpa do commit `1bd1ae5` (`git archive`): as 39 saídas CSV/JSON dessas cinco
análises conferem com as versões commitadas. 37 são idênticas byte a byte e 2 diferem só em metadados (data e hash).

Os steps anteriores têm os próprios scripts de entrada: `step01_audit/run_step01_audit.sh`,
`step02_contracts/run_step02_contracts.sh`, `step08_final_analysis/run_step08.sh` e
`step08d_scientific_audit/run_step08d.sh`.

### Medições (com Cassandra)

Os datasets S0–S3 (cerca de 3,6 GB em `../../scales_benchmarks_data/`, fora do Git) são regenerados por
`step03_datasets/run_generation.sh` e conferidos pelos manifestos SHA-256 do Step 3.

O código de medição de cada campanha está na própria pasta (`code/`, `harness/`, `env/`), junto do freeze do protocolo e
dos scripts de criação do cluster. Refazer uma campanha completa leva dias por escala; os prompts em
`methodology_specs/` descrevem a sequência que foi seguida em cada máquina.

## O que não está no Git

São arquivos grandes demais para o GitHub. Ficaram nas máquinas de origem, e o SHA-256 de cada um está em
[`RAW_EXCLUDED_FROM_GIT_step08d_13.sha256`](RAW_EXCLUDED_FROM_GIT_step08d_13.sha256) (238 arquivos) e nos manifestos de
cada step:

| O quê | Para que serve | Necessário para as análises? |
|---|---|---|
| `responses/*.pkl.gz` do TSBS (até 2,8 GB cada) | respostas completas das consultas, para refazer a checagem de corretude | não: a latência e o veredito de corretude de cada consulta estão em `runs/**/raw_records.csv`, versionado |
| `outboxes/`, `seed_outboxes/` do TPCx (~130 MB cada) | bancos SQLite da ingestão | não |
| `outbox/*.tar` | pacotes de transferência entre máquinas | não |
| traces brutos dos Steps 4 e 5 | latências individuais | não: os resumos estão versionados |
| datasets S0–S3 | entrada das medições | não; regeneráveis pelo Step 3 |
