# STEP 06 — Medição (blocos autônomos)

O orçamento começou a contar em 2026-12-01 02:44 UTC, com `BUDGET_HOURS` = 48. A sequência terminou em 2026-12-02 14:52 UTC
(~36 h de relógio, incluindo ~7 h com o host fora do ar).

## Blocos

| bloco | braço / versão | protocolo | unidades válidas | leituras conferidas pelo oráculo | duração |
|---|---|---|---|---|---|
| SMOKE | A (4.1.12, RF3) | 1 passada por op. | — | 170 ops, 0 divergências | 0,4 h |
| A_SF1 | A (4.1.12, RF3, LOCAL_QUORUM) | SchemaLens, 5 rep. a frio | 5/5 | 34.560 / 34.560 | 3,6 h |
| R_SF1 | R (4.1.1, RF1, LOCAL_ONE) | Mozaffari, 10 runs × W1–W5 + sensibilidade 1ª página | 62/62 | 10.000 / 10.000 (+1.200 de 1ª página, não conferíveis por definição) | 6,3 h |
| C6R_SF1 | A | SchemaLens, 5 rep. (ablação) | 5/5 | 5.760 / 5.760 | 0,6 h |
| B_SF1 | B (4.1.1, RF3, LOCAL_QUORUM) | SchemaLens, 5 rep. | 5/5 | 34.560 / 34.560 | 3,4 h |
| ROB_SF1 | R | Mozaffari, 11 proporções × 10 runs | 110/110 | 34.000 / 34.000 | 9,3 h |
| A_SF2_H | — | — | — | — | `NOT_RUN_HARNESS_NOT_PREPARED` |
| A_SF4_H | — | — | — | — | `SKIPPED_BUDGET` (projeção 15,1 h > 12,0 h restantes) |
| A_SF6_H, A_SF8_H, A_SF10_H, A_SF10_V | — | — | — | — | `SKIPPED_DISK` (preflight do Step 01) |

Em todos os blocos: **0 erros, 0 operações censuradas (≥ 900 s), 0 divergências do oráculo** e estado restaurado em todas as
implantações. Os brutos estão em `*/raw/*.jsonl.gz`, com SHA-256 em `*/RAW_SHA256.json`. Também estão em cada bloco o
`CORRECTNESS.json`, o `STORAGE.json` (tablestats + du) e a telemetria `monitor_*.csv`.

## Incidentes e desvios (todos preservados e documentados)

1. **Monitor de invalidação** inoperante nas repetições 0–1 do A_SF1, por defeito meu. Foi corrigido e as duas repetições passaram por
   auditoria a posteriori nos logs do Cassandra. Ver `manifests/INCIDENT_MONITOR_REP0_REP1.md` e `A_SF1/POSTHOC_VALIDITY_REP{0,1}.json`.
2. **Queda do host** (01/12, 02:06 → 08:59, journal cortado sem desligamento ordenado). A repetição 2 do A_SF1 foi interrompida, o bruto
   parcial ficou preservado como `*.INTERRUPTED_HOST.partial.gz`, e o runner ganhou retomada no nível de repetição/execução.
3. **R_SF1, tentativa 1 — defeito do cliente:** o modo "1ª página" vazou para as execuções principais das configurações de Mozaffari.
   - A tentativa foi preservada em `R_SF1_attempt1_CLIENT_DEFECT/` (com `DEFECT.md`) e o bloco foi refeito por inteiro.
   - Por isso a ordem real foi A → R(defeituoso) → C6R → R(refeito) → B → ROB.
4. **Carga do B_SF1:** um `WriteTimeout` em CL=ALL travou o pool de carga (a exceção não pôde ser repassada ao processo principal).
   - O carregador foi corrigido: retentativa por linha, concorrência 16.
   - Os keyspaces parciais do braço B (criados pela campanha, sem medição) foram removidos e recarregados, com registro em
     `manifests/CLEANUP_LOG.json`.
5. **Rótulos dos blocos de escala:** o runner gravou `SKIPPED_BUDGET` por um ramo fixo, não por projeção.
   - Os rótulos foram corrigidos em `*/STATUS_CORRECTION.json` e no `CAMPAIGN_COMPLETENESS.csv`, usando a duração medida do A_SF1 e o
     preflight de disco.
   - O SF2_H **caberia no tempo**, mas não rodou: o esquema de Mozaffari para SF > 1 (TUML com `Freq=intermittent`, proposto no Step 01)
     não foi gerado no Step 05.
6. **Compactações durante a medição:** o pré-registro previa "isolation guard (0 compactações)". Houve compactações de
   `departments_works_employees`, induzidas pela própria carga (U2 propagado à cópia desnormalizada, ~37 mil linhas por U2, e os
   desfazimentos). Não são interferência de fundo. Ficam registradas como mecanismo, e a repetição não foi invalidada; é um desvio declarado.
7. **Ordem de proporções na robustez:** a ordem alfabética dos rótulos (0, 10, 100, 20, …) não afeta o protocolo, porque as sequências
   são fixas e o estado é restaurado após cada execução.

## Ambiente

- **Braço A:** cluster pré-existente `sl_scales_tsdb_rf3` (só os keyspaces `mzf_*` foram criados; nada pré-existente foi alterado).
- **Braços R/B:** cluster novo `mzf_r_*`, com `cassandra@sha256:7772bea6…` (4.1.1).
- **Recursos por nó:** os mesmos nos dois clusters (cpusets 0-3 / 4-7 / 12-15, 6 GiB sem swap, heap 2G).
- **Cliente:** CPUs 8–11, driver 3.30.1.
- **Contêiner alheio:** `imdb_mongodb_alt` (do usuário, ~1% de CPU) ficou ativo o tempo todo; registrado como isolamento parcial.

## Testes

`tests/test_step06.py`: 5/5 (hashes dos brutos, pré-registro anterior a todo bruto, oráculo e status, completude e correções, escopo da
limpeza).
