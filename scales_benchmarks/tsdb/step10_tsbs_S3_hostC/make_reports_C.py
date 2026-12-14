"""Machine C, FASE C4: builds the TSBS S3 reports from the frozen analyze10 outputs (no recomputation of latencies;
only tabulation, S1->S3 growth ratios and comparisons). D10 is added to the protocol label here because the frozen
run10/analyze10 hard-code 'D1;D2;D3;D8;D9;D11;D12' (see PROTOCOL_DEVIATIONS.md).
    python make_reports_C.py
"""
import csv, json
from collections import defaultdict
from pathlib import Path

H = Path(__file__).resolve().parent
S3 = H / 'runs/S3_C/analysis'; P1 = H / 'runs/pilot_S1_C/analysis'; PA = H / 'pilot_A/analysis'
DEV = 'D1;D2;D3;D8;D9;D10;D11;D12'
LBL = f'TSBS-DL-1.0 · máquina C · desvios {DEV}'
ORDER = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B', 'H1-AA']
NOTE_PT = ('Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12; S3 só coorte natural, D10); '
           'não diretamente comparável com o protocolo exaustivo de S0/S1.')
NOTE_EN = ('Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12; S3 natural cohort only, D10); '
           'not directly comparable with the exhaustive S0/S1 protocol.')


def rd(p):
    return list(csv.DictReader(open(p)))


def f(x, n=3):
    return '—' if x in ('', None) else f'{float(x):.{n}f}'


agg = {r['alias']: r for r in rd(S3 / 'AGGREGATE.csv')}
cls = defaultdict(dict)
for r in rd(S3 / 'CLASS_TABLE.csv'):
    cls[r['query_class']][r['alias']] = r
sto = {r['alias']: r for r in rd(S3 / 'STORAGE.csv')}
con = rd(S3 / 'CONTRASTS.csv')
win = rd(S3 / 'WINDOWS.csv')
cost = {r['alias']: r for r in rd(S3 / 'COST_PER_VARIANT.csv')}
an = json.loads((S3 / 'ANALYSIS.json').read_text())
agg1 = {r['alias']: r for r in rd(P1 / 'AGGREGATE.csv') if r['cohort'] == 'natural'}
aggA = {r['alias']: r for r in rd(PA / 'AGGREGATE.csv') if r['cohort'] == 'natural'}
cls1 = defaultdict(dict)
for r in rd(P1 / 'CLASS_TABLE.csv'):
    if r['cohort'] == 'natural':
        cls1[r['query_class']][r['alias']] = r
sto1 = {r['alias']: r for r in rd(P1 / 'STORAGE.csv')}
run = json.loads((H / 'runs/S3_C/RUN.json').read_text())
r5 = json.loads((H / 'calibration_R5/R5_CALIBRATION_C.json').read_text())
fz_sha = run['protocol_freeze']['sha256']

dev_table = """| ID | Mudança | Benchmark | Natureza | Aplica-se a esta campanha (C, TSBS S3) |
|---|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 30 s, ou 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo | sim, deadline 60 s (R1 atendida em S3) |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global | sim, 8 variantes |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2) | TSBS | escopo | sim, 3 rodadas (R2 não atendida; limitação declarada por A) |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão | não |
| D5 | Outbox gravado em lotes | TPCx | contabilidade do cliente | não |
| D6 | Estado semente restaurado de snapshot | TPCx | preparação | não |
| D7 | Limpeza (DROP) das keyspaces de execuções novas | TPCx | ambiente | não (nenhuma keyspace foi apagada em C) |
| D8 | Oráculo calculado uma vez antes da campanha e conferência de todas as respostas depois da janela | TSBS | momento da validação | sim (oracle10, conferência após cada janela) |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação | sim |
| D10 | TSBS S3 só na coorte natural | TSBS | escopo | sim |
| D11 | S2 e S3 medidos em máquinas diferentes, réplicas com mesmo hardware, imagem e configuração, com calibração em S0/S1 | ambos | ambiente | sim (máquina C; paridade em ENV_PARITY_REPORT.md; calibração R5 em S1) |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise | sim |
"""

# ------------------------------------------------------------------ tables
def t_agg():
    L = ['| variante | N | QCR (%) | TR (%) | ERR (%) | CML (s) | IC95 CML rep (s) | p50 lim. (s) | p95 lim. (s) | p99 lim. (s) |',
         '|---|---|---|---|---|---|---|---|---|---|']
    for a in ORDER:
        r = agg[a]
        cen = lambda k: ' †' if r[f'{k}_censored'] == 'True' else ''
        L.append(f"| {a} | {r['N']} | {f(r['QCR_u'],2)} | {f(r['TR_u'],2)} | {f(r['ERR_u'],2)} | {f(r['CML_u_s'])} | "
                 f"[{f(r['CML_u_t95_lo_s'])}, {f(r['CML_u_t95_hi_s'])}] | {f(r['p50_capped_s'])} | {f(r['p95_capped_s'])}{cen('p95')} | {f(r['p99_capped_s'])}{cen('p99')} |")
    L.append('\n† percentil censurado: cai no deadline (60 s); é um limite inferior, não uma latência observada (R6).')
    return '\n'.join(L)


def t_class(metric):
    L = ['| classe | template | pop. completa | ' + ' | '.join(ORDER) + ' |', '|---|---|---|' + '---|' * len(ORDER)]
    for c in sorted(cls):
        d = cls[c]; r0 = d['H1']
        cells = []
        for a in ORDER:
            r = d[a]
            if metric == 'CML':
                cells.append(f(r['CML_s']))
            elif metric == 'TR':
                cells.append(f(r['TR'], 0))
            elif metric == 'QCR':
                cells.append(f(r['QCR'], 0))
            elif metric == 'p':
                fl = lambda k: '†' if r[f'{k}_censored'] == 'True' else ''
                cells.append(f"{f(r['p50_capped_s'],2)}{fl('p50')}/{f(r['p95_capped_s'],2)}{fl('p95')}/{f(r['p99_capped_s'],2)}{fl('p99')}")
            elif metric == 'ERR':
                cells.append(f"{f(r['ER'],0)}/{f(r['IR'],0)}/{f(r['INF'],0)}")
        L.append(f"| {c} | {r0['template']} | {'sim' if r0['full_population'] == 'True' else 'não'} | " + ' | '.join(cells) + ' |')
    return '\n'.join(L)


def t_storage():
    L = ['| variante | tabelas | writes | bytes vivos (S3) | du 3 réplicas (S3) | maior partição (bytes) | bytes vivos S1 | S3/S1 |',
         '|---|---|---|---|---|---|---|---|']
    for a in ORDER:
        r = sto[a]; r1 = sto1.get(a)
        g = int(r['live_bytes']) / int(r1['live_bytes']) if r1 else float('nan')
        L.append(f"| {a} | {r['tables']} | {int(r['writes']):,} | {int(r['live_bytes'])/1e9:.3f} GB | {int(r['du_bytes_3_replicas'])/1e9:.3f} GB | "
                 f"{int(r['max_partition_bytes']):,} | {int(r1['live_bytes'])/1e6:.1f} MB | {g:.1f}× |" if r1 else '')
    return '\n'.join(L)


def t_growth():
    L = ['| variante | CML S1 C (s) | CML S3 C (s) | S3/S1 | QCR S1 → S3 (%) | TR S1 → S3 (%) | CML S1 A (s) |', '|---|---|---|---|---|---|---|']
    for a in ORDER:
        s1, s3, sa = agg1[a], agg[a], aggA[a]
        L.append(f"| {a} | {f(s1['CML_u_s'])} | {f(s3['CML_u_s'])} | {float(s3['CML_u_s'])/float(s1['CML_u_s']):.1f}× | "
                 f"{f(s1['QCR_u'],1)} → {f(s3['QCR_u'],1)} | {f(s1['TR_u'],1)} → {f(s3['TR_u'],1)} | {f(sa['CML_u_s'])} |")
    return '\n'.join(L)


def t_growth_class():
    L = ['| classe | pop. completa | CML S1 H1 (s) | CML S3 H1 (s) | S3/S1 H1 | TR S3 H1 (%) | CML S1 B (s) | CML S3 B (s) | TR S3 B (%) |',
         '|---|---|---|---|---|---|---|---|---|']
    for c in sorted(cls):
        a3, a1 = cls[c], cls1[c]
        rt = float(a3['H1']['CML_s']) / float(a1['H1']['CML_s']) if float(a1['H1']['CML_s']) > 0 else float('nan')
        L.append(f"| {c} | {'sim' if a3['H1']['full_population'] == 'True' else 'não'} | {f(a1['H1']['CML_s'],4)} | {f(a3['H1']['CML_s'],4)} | {rt:.1f}× | "
                 f"{f(a3['H1']['TR'],0)} | {f(a1['B']['CML_s'],4)} | {f(a3['B']['CML_s'],4)} | {f(a3['B']['TR'],0)} |")
    return '\n'.join(L)


def t_contrasts():
    L = ['| a | b | papel | razão CML a/b | IC95 bootstrap (rep.) | piso A/A (%) | veredito | Δ QCR (p.p.) |', '|---|---|---|---|---|---|---|---|']
    for r in con:
        L.append(f"| {r['a']} | {r['b']} | {r['role']} | {f(r['CML_ratio'],4)} | [{f(r['ci95_lo'],4)}, {f(r['ci95_hi'],4)}] | {f(r['aa_floor_pct'],2)} | {r['verdict']} | {f(r['QCR_diff_pp'],2)} |")
    return '\n'.join(L)


def t_windows():
    L = ['| rep | tentativa | status | janela (s) | aquecimento (s) | rodadas medidas (s) | drenagem (s) | corretas | timeouts | incorretas | erros |',
         '|---|---|---|---|---|---|---|---|---|---|---|']
    for r in win:
        L.append(f"| {r['rep']} | {r['attempt']} | {r['status']} | {r['window']} | {r['warmup']} | {r['timed_rounds']} | {r['drain_total']} | "
                 f"{r['n_completed_correct']} | {r['n_timeout']} | {r['n_incorrect']} | {r['n_error']} |")
    return '\n'.join(L)


sr = an['subset_relative']['natural']
valid = [w for w in win if w['status'] == 'VALID']
tot_h = sum(float(w['window']) + float(w['cold_restart']) + float(w['oracle_check']) for w in win) / 3600

# ------------------------------------------------------------------ main report
rep = f"""# STEP 10 — TSBS S3 na máquina C (coorte natural) — relatório

Rótulo de todos os números: **{LBL}**. Freeze `PROTOCOL_TSBS_DL_FREEZE.json` sha256 `{fz_sha}`.

## Protocolo e desvios em relação ao Step 7

Esta campanha usa o protocolo TSBS-DL-1.0 (especificação em `SchemaLens_novo_protocolo_TPCx_TSBS.md`), e não o protocolo
exaustivo do Step 7. Em relação ao Step 7:

{dev_table}
Observação sobre o rótulo: o código congelado do pacote (run10.py/analyze10.py) grava `deviation_ids =
D1;D2;D3;D8;D9;D11;D12` nos registros brutos e nas tabelas de análise, sem D10. O código não foi alterado (está congelado,
hash conferido). D10 vale para toda esta campanha (S3 só coorte natural) e foi acrescentado nos relatórios e nas tabelas
deste diretório. Ver `PROTOCOL_DEVIATIONS.md`.

Outras observações de execução (não são desvios de protocolo):
- Uma janela (rep 1, tentativa 1) foi descartada pelo guard de isolamento herdado do Step 7 e repetida, como manda a regra.
  A infraestrutura passou nessa janela (swap 0, sem OOM, sem pausa da JVM > 5 s, 3 nós UN) e não houve linha nova de
  compaction_history nas keyspaces medidas. O código congelado não grava qual amostra reprovou. Os logs dos nós mostram
  compactações de milissegundos só em tabelas de sistema (`system.sstable_activity*`, `system_schema.*`) cerca de 1 h após
  o reinício a frio, dentro dessa janela. As respostas descartadas estão em `runs/S3_C/discarded/` e não entram em nenhuma
  métrica.
- Nenhuma interrupção de processo (não há `INTERRUPTIONS.json` gerado pelo run10; ver `INTERRUPTIONS.json` deste diretório).
- Nenhuma resposta incorreta em nenhuma janela (D8: todas as respostas foram conferidas contra o oráculo após cada janela).

## 1. Execução

- Cluster: 3 nós Cassandra 4.1.12 (imagem `cassandra@sha256:25f6a4d5…`), NTS dc1:3, LOCAL_QUORUM, réplica de A (paridade em
  `ENV_PARITY_REPORT.md`: nenhum item crítico diferente).
- Dados: TSBS cpu-only S3 (40 000 hosts), seed 20261117, extração aninhada do Step 4A; byte a byte idênticos aos de A exceto o
  campo MTIME do cabeçalho gzip (prova em `data/GZIP_MTIME_PROOF_C.json`). 8 keyspaces `v1tsbs_c10b3a_*` carregadas com o
  loader do Step 6 e validadas exaustivamente (contagem + digest multiconjunto), 8/8 PASS (`data/LOAD_S3_C.json`).
- Oráculo S3 em lotes (oracle10), pré-calculado: `oracle_S3/` (2 348 s).
- Medição: `run10.py measure --scale S3 --tag c10b3a --rounds 3 --deadline 60 --reps 5 --cohorts natural`, ordem
  contrabalanceada congelada (semente {run['seed_base']}), 1 rodada de aquecimento (D9), reinício a frio e flush gate antes
  de cada janela, `INBOX/MEASURING` presente durante cada janela.
- Início {run['created_utc']}, fim {run['finished_utc']}; {len(valid)} janelas válidas + 1 descartada; tempo de janelas ≈ {tot_h:.1f} h
  (projeção pré-campanha: {r5['S3_projection_total_window_h']['C']:.1f} h, < 48 h; P3 não acionado).

{t_windows()}

## 2. Métricas agregadas (pesos uniformes por classe; 16 classes × 3 rodadas × 5 reps = 240 por variante)

{t_agg()}

Ordem R4 (natural): {' < '.join(an['r4_order']['natural'])}. Piso A/A (H1 vs H1-AA): {an['aa_floor_pct']['natural']:.2f}%.

Leitura: em S3, 4 classes de população completa ficam inteiramente censuradas (TR 100%) em todas as variantes
(NQ11, NQ12, NQ14, NQ15) e NQ16 tem TR 60% em todas; NQ10 completa dentro do deadline em todas as variantes
exceto B (TR 20%). Por isso QCR é 71,25% para todas as variantes H e Raw e 70,0% para B; o CML (≈ 21,0–21,5 s) é
dominado pelas classes censuradas, que contribuem 60 s cada. p95 e p99 agregados caem no deadline e são censurados (†).

## 3. Por classe

### 3.1 CML por classe (s; consultas censuradas contam o deadline)

{t_class('CML')}

### 3.2 TR por classe (%)

{t_class('TR')}

### 3.3 QCR por classe (%)

{t_class('QCR')}

### 3.4 p50/p95/p99 limitados por classe (s; † = censurado, limite inferior)

{t_class('p')}

### 3.5 Erros por classe (ER/IR/INF, %)

Todas as classes e variantes: ER 0, IR 0, INF 0.

## 4. Comparação com B e com Raw (contrastes no nível da repetição, bootstrap pareado)

{t_contrasts()}

Veredito (refere-se às colunas a e b, não à variante B): A_FASTER = a mais rápida, B_FASTER = b mais rápida; só quando o IC95 exclui 1 **e** a diferença passa do piso A/A; caso contrário TIE. Na linha `B vs H2`, B_FASTER significa que H2 (coluna b) é mais rápida que B.
Contra B, H2, H3 e H4 são mais rápidos (≈ 2%), e H1, H5 e Raw empatam. Contra Raw, todas as variantes H empatam. As diferenças
entre as variantes H e Raw em S3 são ≤ 1,3%, abaixo ou perto do piso A/A, e todas têm a mesma QCR (71,25%); B perde 1,25 p.p.
de QCR por causa de NQ10.

## 5. Métricas relativas ao subconjunto (sem regret global, D2)

- Melhor variante do subconjunto (R4): **{sr['best_in_subset_R4']}**; melhor membro HBench: {sr['best_HBench_member_R4']}.
- Conjunto empatado com a melhor: {', '.join(sr['tie_set_with_best'])} (B fora do conjunto).
- CML de H1 relativo à melhor do subconjunto: +{100*sr['H1_CML_relative_to_best_in_subset']:.2f}%.
- Não se calcula regret global: o subconjunto tem 8 variantes de um espaço maior (D2).

## 6. Crescimento S1 → S3 (máquina C; S1 = piloto de calibração em C, coorte natural, 6 rodadas, deadline 60 s)

{t_growth()}

Por classe (H1 e B):

{t_growth_class()}

Leitura: em S1 nada é censurado e todas as variantes ficam abaixo de 1 s de CML; em S3 (100× mais hosts) o CML sobe ≈ 25×,
puxado pelas classes de população completa, que passam a bater no deadline. As classes que não são de população completa (NQ01–NQ09, NQ13)
permanecem rápidas em S3 (centésimos de segundo; NQ09 ≈ 0,5–0,8 s). A diferença relativa entre as variantes encolhe em S3
porque o deadline iguala as classes censuradas. Os números de S1 vêm do piloto (6 rodadas) e os de S3 de 3 rodadas.

## 7. Armazenamento (S3, após flush; `live_bytes` e `du` das 3 réplicas conforme analyze10/STORAGE.csv)

{t_storage()}

## 8. Calibração R5 e comparação com A

Calibração descritiva (R5) em S1, mesmo piloto de A (`calibration_R5/R5_CALIBRATION_C.md`): razão C/A do CML mediana
{r5['ratio_summary']['median']:.3f} (mín {r5['ratio_summary']['min']:.3f}, máx {r5['ratio_summary']['max']:.3f}); Kendall τ da
ordem: natural {r5['kendall_tau_CML']['natural']}, aligned {r5['kendall_tau_CML']['aligned']}; critério R1 idêntico em A e C.
Na coorte natural de S1, as variantes H e Raw estão dentro do piso A/A nas duas máquinas, então a ordem entre elas não é
informativa; B é a pior nas duas.

## 9. Limitações

- 3 rodadas por repetição em S3 (D3); A declarou que o critério R2 não foi atendido.
- p95/p99 agregados e de 5 classes estão censurados (limite inferior); nenhuma latência foi estimada ou imputada (R6).
- S3 foi medido só na máquina C; a comparação com A é feita pela calibração R5 em S1, que é descritiva.
- Uma janela descartada pelo guard de isolamento (seção "Protocolo e desvios").

## 10. Arquivos

- `runs/S3_C/RUN.json`, `runs/S3_C/raw_records.csv` (registros brutos, todas as linhas com protocol_version, machine_id,
  cohort_scope, deviation_ids), `runs/S3_C/analysis/*.csv` e `ANALYSIS.json` (analyze10, congelado).
- `TABLES_FOR_ARTICLE.md`, `PROTOCOL_DEVIATIONS.md`, `ENV_PARITY_REPORT.md`, `INTERRUPTIONS.json`.
- `HASHES_BEFORE.sha256`, `HASHES_AFTER.sha256`, `HASHES_DIFF.txt`.
"""
(H / 'STEP10_TSBS_S3_REPORT.md').write_text(rep)

# ------------------------------------------------------------------ deviations
devs = f"""# PROTOCOL_DEVIATIONS — step10_tsbs_S3_hostC (máquina C, TSBS S3)

Protocolo: TSBS-DL-1.0. Rótulo efetivo desta campanha: **{DEV}**.

| ID | Desvio | Justificativa | Evidência |
|---|---|---|---|
| D1 | Deadline lógico por consulta de 60 s, censura, métricas QCR/TR/CML e quantis limitados | O protocolo exaustivo do Step 7 não termina em S3; R1 atendida em S3 (8 de 12 classes de população completa com TR > 50% a 30 s em todas as variantes), então deadline 60 s | `PROTOCOL_TSBS_DL_FREEZE.json`, `analysis_a2/A2_DECISIONS.json` |
| D2 | Subconjunto de 8 variantes (H1–H5, Raw, B, H1-AA) | Orçamento; sem regret global, só métricas relativas ao subconjunto | `PROTOCOL_TSBS_DL_FREEZE.json` |
| D3 | 3 rodadas em S3 | Regra R2; o critério não foi atendido e a limitação foi declarada por A | `analysis_a2/R2_ROUND_SUBSAMPLING.csv`, `bundle_A/DECISIONS_A.json` |
| D8 | Oráculo em lotes calculado uma vez (oracle10) e conferência de todas as respostas após cada janela | Memória limitada em S3; equivalência do oracle10 provada por A em S0–S2, e o oráculo S1 de C é igual ao de A | `manifests/ORACLE_EQUIVALENCE*.json`, `manifests/ORACLE_S1_EQUALS_A.json` |
| D9 | 1 rodada de aquecimento sujeita ao deadline | Preparação congelada no pacote | `code/run10.py` |
| D10 | S3 só na coorte natural | Orçamento; a coorte alinhada fica em S0–S2 | comando de medição `--cohorts natural`; `runs/S3_C/RUN.json` |
| D11 | S3 medido na máquina C, réplica de A | Paralelismo entre máquinas; paridade verificada (nenhum item crítico diferente) e calibração R5 em S1 | `ENV_PARITY_REPORT.md`, `ENV_FINGERPRINT_C.json`, `calibration_R5/` |
| D12 | Inferência principal no nível da repetição | Hierarquia rep → rodada → consulta | `runs/S3_C/analysis/CONTRASTS.csv` |

Não se aplicam (TPCx): D4, D5, D6, D7. Nenhuma keyspace foi apagada em C.

## Notas de rotulagem e execução

1. **D10 ausente do rótulo gravado pelo código congelado.** `run10.py` e `analyze10.py` gravam `deviation_ids =
   D1;D2;D3;D8;D9;D11;D12` nos registros brutos e nas tabelas de análise. O código está congelado (hashes conferidos com o
   freeze) e não foi alterado. D10 se aplica a toda esta campanha e foi acrescentado em `STEP10_TSBS_S3_REPORT.md` e
   `TABLES_FOR_ARTICLE.md`. Na consolidação, leia `deviation_ids` dos arquivos de `runs/S3_C/` como `{DEV}`.
2. **Janela descartada pelo guard de isolamento** (rep 1, tentativa 1; 09:56–13:12 UTC de 04/12). Infraestrutura aprovada,
   compaction_history sem linhas novas das keyspaces medidas. A amostra exata que reprovou não é gravada pelo código
   congelado. Os logs dos nós mostram compactações de milissegundos em tabelas de sistema cerca de 1 h após o reinício a
   frio. A janela foi repetida (tentativa 2, VALID), como manda a regra herdada do Step 7; as respostas descartadas estão em
   `runs/S3_C/discarded/` e não entram em métricas. Não é um desvio de protocolo.
3. **Ponte do carregamento S3.** As keyspaces S3 foram carregadas por `data/load_s3_C.py`, que reproduz a configuração de
   carga TSBS do run7 (loader do Step 6 + validação exaustiva), antes de o pacote chegar. Depois, `run10.py load --scale S3
   --tag c10b3a` gerou o `load_S3/LOAD.json` no formato do pacote, com as tabelas de armazenamento. Os dados carregados são os
   mesmos (writes e digests por tabela registrados).
4. **Equivalência dos dados.** Os arquivos .gz gerados em C diferem dos de A só no campo MTIME do cabeçalho gzip (bytes 4–8);
   o conteúdo é byte a byte idêntico (`data/GZIP_MTIME_PROOF_C.json`). Não é uma mudança de dados.
"""
(H / 'PROTOCOL_DEVIATIONS.md').write_text(devs)

# ------------------------------------------------------------------ article tables
art = f"""# TABLES_FOR_ARTICLE — TSBS S3 (máquina C, coorte natural)

**Nota (PT):** {NOTE_PT}

**Note (EN):** {NOTE_EN}

Rótulo: {LBL}. Deadline 60 s; 3 rodadas; 5 repetições válidas; 16 classes de consulta; pesos uniformes por classe.

## Tabela 1 — Métricas agregadas por variante (S3, natural)

{t_agg()}

*{NOTE_PT}* / *{NOTE_EN}*

## Tabela 2 — Contrastes contra B e Raw (nível da repetição)

{t_contrasts()}

Veredito refere-se às colunas a/b (A_FASTER = a mais rápida; B_FASTER = b mais rápida). / Verdict refers to columns a/b.

*{NOTE_PT}* / *{NOTE_EN}*

## Tabela 3 — TR por classe (%)

{t_class('TR')}

*{NOTE_PT}* / *{NOTE_EN}*

## Tabela 4 — CML por classe (s)

{t_class('CML')}

*{NOTE_PT}* / *{NOTE_EN}*

## Tabela 5 — Crescimento S1 → S3 (máquina C)

{t_growth()}

*S1: piloto de calibração em C (6 rodadas, deadline 60 s, sem censura). {NOTE_PT}* / *S1: calibration pilot on C (6 rounds, 60 s deadline, no censoring). {NOTE_EN}*

## Tabela 6 — Armazenamento (S3)

{t_storage()}

*{NOTE_PT}* / *{NOTE_EN}*

## Parágrafo de método (PT)

As escalas S2 e S3 foram medidas com o protocolo de deadline limitado TSBS-DL-1.0, e não com o protocolo exaustivo de S0/S1.
Cada consulta tem um deadline lógico (D1; 60 s no TSBS, pela regra R1), e as consultas que o ultrapassam são censuradas; as
métricas são a taxa de conclusão correta (QCR), a taxa de timeout (TR), a latência média censurada (CML) e quantis limitados.
Mede-se um subconjunto de 8 variantes, sem regret global (D2), com 3 rodadas em S3 (D3). O oráculo é calculado uma vez antes
da campanha e todas as respostas são conferidas depois de cada janela (D8); há 1 rodada de aquecimento sujeita ao deadline
(D9). Em S3 o TSBS é medido só na coorte natural (D10). As escalas foram medidas em máquinas réplicas com o mesmo hardware,
imagem e configuração, com calibração em S1 (D11). A inferência principal é feita no nível da repetição (D12). D4–D7 se
aplicam só ao TPCx.

## Method paragraph (EN)

Scales S2 and S3 were measured under the bounded-deadline protocol TSBS-DL-1.0 rather than the exhaustive S0/S1 protocol.
Each query has a logical deadline (D1; 60 s for TSBS, by rule R1), and queries that exceed it are censored; the metrics are
the query completion rate (QCR), the timeout rate (TR), the censored mean latency (CML) and capped quantiles. A subset of 8
variants is measured, without global regret (D2), with 3 rounds at S3 (D3). The oracle is computed once before the campaign
and every answer is checked after each window (D8); there is 1 warm-up round subject to the deadline (D9). At S3, TSBS is
measured on the natural cohort only (D10). Scales were measured on replica machines with the same hardware, image and
configuration, calibrated at S1 (D11). The primary inference is at the repetition level (D12). D4–D7 apply only to TPCx.
"""
(H / 'TABLES_FOR_ARTICLE.md').write_text(art)

intr = {'run': 'S3_C', 'process_interruptions': [], 'discarded_windows': [
    {'rep': 1, 'attempt': 1, 'status': 'DISCARDED_GUARD', 'started_utc': run['repetitions']['1']['attempts'][0]['started_utc'],
     'finished_utc': run['repetitions']['1']['attempts'][0]['finished_utc'],
     'reason': 'isolation guard (active-compaction sample or guard query error; compaction_history_new_rows=0; infrastructure passed)',
     'action': 'window repeated (attempt 2 VALID)', 'responses': 'runs/S3_C/discarded/rep1_attempt1.csv'}]}
(H / 'INTERRUPTIONS.json').write_text(json.dumps(intr, indent=2) + '\n')
print('ok')
