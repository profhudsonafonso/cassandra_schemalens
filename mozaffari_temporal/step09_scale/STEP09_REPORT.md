# Step 09 — Escala (item 6 da revisão)

## O que foi feito

- **Esquema de Mozaffari para SF > 1.** O TUML publicado (`Works`/`Manages` com `durable`/`single`) gera cópias chaveadas por
  (dept_no, emp_no). Com elas, os intervalos repetidos do escalonamento horizontal se sobrescrevem (achado do Step 01).
  - O próprio modelo deles representa intervalos repetidos com `freq=intermittent`.
  - A única alteração foi essa marca numa cópia do TUML: `TUML_intermittent.json`.
  - O notebook deles, sem modificação, gera as 16 configurações em `configs_intermittent/`, com `<Rel>_StartTime` na chave de
    clustering das cópias (`MZF_INTERMITTENT_SPACE.json`).
- **Escolhas por SF, sem latência** (`scale09.py`):
  - modelo de custo deles com as características medidas em cada SF, tanto com o TUML publicado quanto com o `intermittent`
    (`MZF_CHOICES_BY_SCALE.csv`);
  - Stage 7/8 V3 do SchemaLens com as estatísticas de cada SF (`SL_CHOICES_BY_SCALE.json`, `stage78_by_scale/`). O adaptador congelado
    não foi alterado; só o estado em memória foi trocado.
- **Medição** (`run09.py`): reutiliza o `run06.py` sem modificação.
  - Braço A, protocolo SchemaLens, 5 repetições a frio.
  - Conjunto medido = o conjunto pré-registrado (h1(Wi) congelado no SF1, 16 configurações e cópias A/A).
  - Keyspaces novos `mzf_*_sf2_h` e `mzf_*_sf4_h`, criados pela campanha. Nenhum keyspace pré-existente foi tocado.
- **Análise** (`analysis09.py`): funções do Step 07 sem alteração, com bootstrap, IC t, piso A/A e vereditos H1 e A/B/E.

## Resultados

**Escolhas.** Nenhuma escolha muda até o SF4, nem no modelo de custo de Mozaffari (TUML publicado ou `intermittent`) nem no Stage 7/8
do SchemaLens. O artigo afirma que, no SF4, W3 passa de 2 para 3 direções desnormalizadas. Isso **não se reproduz** com as funções de
custo publicadas.

**Correção.** 0 divergências do oráculo, 0 erros e 0 censuras nos dois blocos:

| bloco | leituras conferidas | status |
|---|---|---|
| A_SF2_H | 34.560 | COMPLETED (5/5 válidas na 1ª tentativa) |
| A_SF4_H | 45.696 | COMPLETED (5/5 válidas; reps 1 e 2 na 2ª tentativa) |

**H1 — h1(Wi) × MZF(Wi), métrica M** (razão = h1 / MZF):

| SF | W1 | W2 | W3 | W4 | W5 |
|---|---|---|---|---|---|
| SF1 (A, Step 07) | 0,468 | 0,468 | 0,454 | 0,457 | 0,777 TIE (piso 83 %) |
| SF2_H | 0,329 | 0,327 | 0,326 | 0,328 | 1,047 TIE (piso 152 %) |
| SF4_H | 0,229 | 0,232 | 0,225 | 0,230 | 0,918 TIE (piso 37 %) |

- Todos os resultados são COMPETITIVE.
- W1–W4 são A_FASTER, com IC bootstrap estreito (±3 %).
- A vantagem do SchemaLens **cresce com a escala**: a razão cai de ~0,46 no SF1 para ~0,33 no SF2 e ~0,23 no SF4.

**Sem Q1 (M_sem_Q1):**

| SF | W1 | W2 | W3 | W4 |
|---|---|---|---|---|
| SF2_H | 0,667 TIE | 0,593 | 0,458 | 0,286 |
| SF4_H | 0,518 | 0,725 | 0,519 | 0,246 |

Todos COMPETITIVE. Exceto W1 no SF2 (TIE), todos são A_FASTER.

## Tentativas invalidadas (achado)

Duas tentativas do A_SF4_H foram abortadas pelo monitor: `rep1_attempt1` e `rep2_attempt1`. Os dados brutos estão preservados em
`A_SF4_H/raw/` e a análise automática está em `out/SCALE_SUMMARY.json` (`invalidated_attempts`).

- Nas duas, o nó `sl_scales_tsdb_rf3_n3` teve pausa de GC de ~53 s (53.776 e 52.939 ms; o limite é 5 s), e os outros nós o viram fora
  de UN.
- Nas duas, a operação travada foi a mesma: Q4 de `MZF_RRDR` no aquecimento, com 56,1 e 55,4 s e resultado correto.
  - Nas tentativas válidas, essa mesma operação levou no máximo 3,0 s, em 600 execuções.
- **Interpretação provável:** pressão de heap (2 GB) ao ler a tabela `Departments` de Mozaffari com conjuntos de referências aninhados
  (`dept_w1m1`, até ~340 mil elementos por departamento no SF4).
  - É um custo de escala do armazenamento em conjuntos aninhados.
  - Não envolve o h1, que não usa conjuntos aninhados.
- A regra pré-registrada se aplicou: refazer uma vez. As duas novas tentativas foram válidas; nenhuma repetição terminou como
  FAILED_INFRASTRUCTURE.

## Limites

- Só escala horizontal até SF4. SF6+ e SF10_V não cabem no disco, pelo preflight do Step 01.
- Só o braço A.
- O esquema `intermittent` segue o modelo dos autores, mas não é o TUML publicado.
