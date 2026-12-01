# STEP 04 — Stage 7/8 V3, congelamento e pré-registro — GATE 04

> **Offline.** Nenhuma latência foi lida. Todas as execuções rodaram sob `guards.firewall()`, e os manifestos registram
> `latency_files_read = []`.
> **Stage 7/8:** é o `unified_stage7_v3` **sem modificação** (`provenance.run_prebenchmark`). O adaptador `adapter_mzf.py` foi
> modelado no adaptador do RUBiS.
> **Atenção:** encontrei um defeito de cenário no meu adaptador depois do congelamento v1 (§3). As correções possíveis mudam o
> cenário aprovado, então **dependem da sua decisão**. O pré-registro final ainda **não** foi gravado; existe só o rascunho
> `PREREGISTRATION_MZF_DRAFT.json`.

## 1. GATE 03 aplicado

- **Decisões registradas:** as aprovações e a citação de U1 no código de Mozaffari (`W2_QueryPlans.py:79-82`,
  `W3_QueryPlans.py:102-105`, `W4_QueryPlans.py:91-94`, `W5_QueryPlans.py:50-52`). U1 é a inserção de um novo salário,
  `salaries = salaries + {…}`. Estão em `step03…/DECISION_LOG.md`.
- **C6-R congelado antes do Stage 7:** `C6R_DEFINITION.json`, SHA-256 `172e4c2f…1644451`. Gravado às 20:22:20; o primeiro artefato
  do Stage 7 é das 20:26:03, e o teste `t09` do Step 03 confere essa ordem.
- **VSF (Eq. 23) e CCR por mistura** (`step03…/VSF_CCR_BY_MIX.csv`):
  - `cover` é a cobertura validada como tabela principal, a mesma definição de `phase2_stages.e13` da V9;
  - "principal ou lookup" fica como variante secundária.

| mistura | P_m | C_m | CCR | VSF | VSF (principal ou lookup) |
|---|---|---|---|---|---|
| W1 | 10 | 7 | 0,300 | 0,571 | 0,571 |
| W2–W4 | 16 | 11 | 0,3125 | 0,364 | 0,545 |
| W5 | 14 | 11 | 0,214 | 0,364 | 0,545 |

## 2. Construção (`adapter_mzf.py`, `run04.py`)

- **Espaço de projeto:**
  - **SL-mix:** o espaço C_m gerado pelo método para cada mistura, com as frequências de Wi.
  - **SL-única:** o espaço das 5 misturas juntas, com as frequências médias (como no RUBiS, D-V3-009).
- **QueryPlans e WritePlans:** `routes.read_options` / `write_needs` da V9, sem modificação.
- **Materialização:** linhas, partições, maior partição e larguras de texto são **exatas no SF1** materializado em memória.
- **Regras de factibilidade e busca:** `support_fn`, `feasible_fn` (cópia completa de toda entidade inserida, admissibilidade de
  supersessão), tabelas obrigatórias e enumeração exaustiva. São as mesmas do adaptador do RUBiS.
- **Congelamento:** `unified_stage7_v3.freeze` está preso aos 4 benchmarks, então uso um wrapper com a mesma lógica:
  - hashes do código V3, das entradas, das saídas 00–11, do cenário e do protocolo;
  - entradas de medição do Step 02;
  - **reexecução em processo novo, byte a byte**;
  - `verify` que aborta em qualquer diferença.

## 3. Resultado congelado v1 e o defeito encontrado

| variante | enumeradas | completas | Pareto | H_bench |
|---|---|---|---|---|
| SL-mix W1 | 512 | **0** | 0 | **vazio** |
| SL-mix W2, W3, W4, W5 | 512 | 1 | 1 | `MZFSL_d8d2717e01` |
| SL-única | 512 | 1 | 1 | `MZFSL_d8d2717e01` |

As 6 variantes estão congeladas e verificadas, e a reexecução em processo novo foi idêntica.

**Defeito (do meu adaptador, não do método):** o cenário de cada mistura inclui operações com **frequência 0**.
- **W1:** U2 (f = 0) torna "não mantíveis" as cópias C004/C008, e o W1 fica sem nenhuma implantação completa.
- **W5:** Q1–Q4 (f = 0) passam a exigir rotas que nunca rodam.

**Corrigir isso não basta:**
- **W1:** sem escritas, nenhuma tabela é "fonte canônica", e a regra estrutural da V3 (D-V3-007) derruba todas as implantações.
- **W5:** `departments` só recebe UPDATE, então U2 não tem onde gravar.

**Integridade:** durante o diagnóstico alterei por engano o `adapter_mzf.py`, que é entrada congelada. **Reverti exatamente**: o
SHA-256 confere com o `00_input_hashes.json` das 6 variantes, e o `verify` passa. As opções de diagnóstico ficaram em
`adapter_mzf_diag.py`.

## 4. Diagnósticos das correções (`diagnostics/`, determinísticos, não congelados)

- **A:** só operações com f > 0, mais a regra da própria V9 "a entidade escrita precisa estar guardada" (`routes.evaluate`).
- **B:** A, mais um **arquivo de retenção** obrigatório: uma tabela C0 por entidade do TUML, que serve de fonte canônica. Segue o
  precedente das `mandatory_tables` do RUBiS V3 e corresponde à forma (b) de armazenamento de D-MZF-006.

| variante | A: completas | B: completas | B: H_bench (rank 1) | rotas de h1 em B |
|---|---|---|---|---|
| SL-mix W1 | 1 | 1 | `35986e6040` | Q1 por `works` por depto; Q2 por `manages` por depto; Q3/Q4 por **cópias completas** (`dept_name` copiado; sem U2 no W1) |
| SL-mix W2–W4 | 1 | 1 | `5deb421c87` | Q1, Q2 iguais; Q3/Q4 por C3+C8 (`department_id`) + `departments_base` |
| SL-mix W5 | **0** | 1 | `d0792827c3` | sem leituras; só as tabelas base/arquivo |
| SL-única | 1 | 1 | `5deb421c87` | igual a W2–W4 |

### Vetores estruturais do H_bench em B (no formato da Tabela 13)

Médias ponderadas pelas frequências.

| variante | req. CQL/leitura | linhas/leitura | bytes/leitura | mutações/escrita | leituras de manutenção | armazenamento lógico | maior partição |
|---|---|---|---|---|---|---|---|
| W1 | 1,000 | 6.633 | 247.890 | 0 | 0 | 138,2 MB | 3,20 MB |
| W2 | 1,359 | 6.449 | 241.007 | 0,20 | 0 | 136,1 MB | 3,20 MB |
| W3 | 1,354 | 8.844 | 330.511 | 0,50 | 0 | 136,1 MB | 3,20 MB |
| W4 | 1,387 | 5.528 | 206.591 | 0,80 | 0 | 136,1 MB | 3,20 MB |
| W5 | 0 | 0 | 0 | 1,00 | 0 | 114,4 MB | ~0 |
| SL-única | 1,367 | 6.928 | 258.909 | 0,50 | 0 | 136,1 MB | 3,20 MB |

O arquivo de retenção domina o armazenamento (~114 MB); ele é idêntico em todas as implantações.

## 5. Ablação C6-R (Stage 7/8 determinístico, sobre a opção B; `diagnostics/B_C6R_v2`)

| variante | H_bench sem C6-R | H_bench com C6-R | **muda?** |
|---|---|---|---|
| W1 | `35986e6040` | `35986e6040` | não |
| W2, W3, W4 | `5deb421c87` | `5deb421c87`, `40c81f7198`, `0042ba907d`, `9da8d09b4b` | **sim** (1 → 4) |
| W5 | `d0792827c3` | `d0792827c3` | não |
| SL-única | `5deb421c87` | as mesmas 4 | **sim** |

**O que muda com C6-R:** o **rank 1 continua o mesmo** em todas as variantes. Entram:
- implantações com cópias completas de `dept_name` (Q3 por C004 e/ou Q4 por C008), mantidas pelo índice reverso;
- quando Q4 usa C008, o custo de U2 sobe para ~36.845 mutações (1.842 a 12.160 mutações ponderadas por operação), o mesmo perfil
  da desnormalização de Mozaffari, em troca de 1 requisição por leitura em vez de 1,36.

**Correção de rodada:** a primeira rodada da ablação (`diagnostics/B_C6R`, mantida como `SUPERSEDED`) tinha um defeito no adaptador
de diagnóstico: a `support_fn` percorria escritas de frequência zero. A v2 corrige isso. A ablação sobre o v1 (`ablation_C6R/`)
herdou o defeito do v1 e também está marcada como `SUPERSEDED`.

**Pela sua regra:** o H_bench muda em W2–W4 e SL-única, então há medição da ablação no Cassandra. Ela fica para o Step 06, com sua
confirmação.

## 6. Pré-registro

`PREREGISTRATION_MZF_DRAFT.json` traz:
- a métrica de decisão (média por operação ponderada por `f_m`, com p50/p95/p99);
- o critério H1 (≤ 1,05 ou empate pelo piso A/A, para `h1` e para o melhor do H_bench);
- a estatística (bootstrap pareado B = 2000, IC t com 5 repetições, sensibilidade hierárquica);
- as regras de invalidação, o tempo-limite de 900 s como censura e as rodadas reduzidas;
- a regra do conjunto medido, a ser concretizada no Step 05.

O arquivo final é gravado **uma vez, em modo exclusivo**, depois da sua decisão e do congelamento v2.

## 7. Testes e integridade

- **Testes:** `tests/test_step04.py`, **6/6**:
  - v1 verifica, e o adaptador é o congelado;
  - reexecução em processo novo idêntica;
  - firewall;
  - defeito v1 e efeito das opções;
  - C6-R congelado e resultado da ablação;
  - nenhuma medição, e pré-registro pendente.
- **Step 03:** 9/9, com `t09` agora conferindo que as decisões e o C6-R precedem o Stage 7.
- **Freezes e hashes protegidos:** ver o fechamento.

## GATE 04 — decisões necessárias

1. **Correção do cenário:** A ou B?
   - **Recomendo B.** É a única que dá uma implantação válida em todas as misturas. Não muda nenhuma regra do método: declara no
     cenário que o banco guarda o TUML inteiro, como faz Mozaffari.
   - Isso altera D-MZF-006: o arquivo deixa de ser só uma forma de relatar armazenamento e passa a ser tabela obrigatória das
     implantações.
   - Depois da decisão, rodo o congelamento **v2** num diretório novo (o v1 fica como `SUPERSEDED_BEFORE_MEASUREMENT`) e gravo o
     `PREREGISTRATION_MZF.json` final.
2. **Ablação C6-R:** o H_bench muda em W2–W4 e SL-única. Confirma a medição das 3 implantações extras como **braço de ablação** no
   Step 06?
3. **|H| = 1 no primário:** em todas as misturas o SL-mix tem uma única implantação completa. Portanto `h1` = `best(H_bench)`, e as
   métricas de preservação dentro de H são triviais. A comparação útil é contra as 16 configurações de Mozaffari (Step 05).
