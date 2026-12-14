"""FASE A5 - STEP10_TSBS_S2_REPORT.md, PROTOCOL_DEVIATIONS.md, TABLES_FOR_ARTICLE.md (+ growth S1->S2 table).

    python report10.py --s2 S2 --s1 pilot_S1      (both runs analysed by analyze10.py first)
Reports in Portuguese; every number carries the protocol label TSBS-DL-1.0 and machine A.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402

DEV_ROWS = [
    ('D1', 'Deadline lógico por consulta: 60 s no TSBS (regra R1), sobre o QueryPlan inteiro; censura, QCR, TR, CML e quantis limitados', 'protocolo novo', 'sim'),
    ('D2', 'Subconjunto de 8 variantes (H1–H5, Raw, B, H1-AA)', 'escopo; sem regret global', 'sim'),
    ('D3', 'Rodadas: 6 em S2 (3 em S3); R2 não atingido, redução mantida e limitação declarada', 'escopo', 'sim'),
    ('D4', 'Compactação/flush da keyspace medida permitidos (TPCx)', 'regra de admissão', 'não (TPCx)'),
    ('D5', 'Outbox em lotes (TPCx)', 'contabilidade do cliente', 'não (TPCx)'),
    ('D6', 'Estado semente por snapshot (TPCx)', 'preparação', 'não (TPCx)'),
    ('D7', 'DROP de keyspaces de execuções novas (TPCx)', 'ambiente', 'não (TPCx)'),
    ('D8', 'Oráculo em lotes pré-calculado por consulta; conferência pós-janela de todas as respostas', 'momento da validação', 'sim'),
    ('D9', 'Aquecimento de 1 rodada, sujeito ao deadline', 'preparação', 'sim'),
    ('D10', 'TSBS S3 só na coorte natural', 'escopo', 'não em S2 (S2 mede as duas coortes)'),
    ('D11', 'S2 na máquina A, S3 na máquina C (réplica), calibração em S1', 'ambiente', 'sim (S2 = máquina A, a mesma do Step 7)'),
    ('D12', 'Inferência principal no nível da repetição', 'análise', 'sim'),
]
JUST = {
    'D1': 'As consultas de população inteira crescem linearmente com os hosts (Step 7: ~10,2× de S0 para S1); sem limite, TSBS S2 levaria ~116–191 h. O deadline cobre chamadas, páginas, retries e processamento no cliente; timeout é resultado (R6), nunca latência imputada.',
    'D2': 'Redução de 26 para 8 variantes por orçamento. Mantidos os 5 HBench, o Raw (competitivo na coorte natural e fora da seleção), o baseline externo B e o controle A/A. Sem regret, Ibest, Inear ou Pareto globais.',
    'D3': 'Orçamento. A subamostragem do S1 (R2) não atingiu τ ≥ 0,8 na coorte natural (0,52), que é plana; o conjunto de empate do melhor se manteve. A redução foi mantida e a limitação é declarada.',
    'D8': 'Remove a pré-checagem por variante (2,85 h no S1) e a comparação dentro do laço. O oráculo em lotes é idêntico ao atual em S0, S1 e S2 (416/416 instâncias por escala, igualdade exata); toda resposta concluída é conferida depois da janela.',
    'D9': 'Uma rodada de aquecimento por repetição, também limitada pelo deadline, em vez de 2 rodadas sem limite.',
    'D11': 'O S2 foi medido na própria máquina A (a do Step 7); o S3 vai para a máquina C, réplica com a mesma imagem e configuração (cápsula), com calibração descritiva em S1 (R5).',
    'D12': 'As 5 repetições a frio são as unidades experimentais; IC t (n = 5) e bootstrap pareado sobre repetições.',
}
NOTE_PT = ('Medido sob o protocolo de deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8, D9, D11, D12; máquina A); não diretamente '
           'comparável com o protocolo exaustivo de S0/S1.')
NOTE_EN = ('Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8, D9, D11, D12; machine A); not directly '
           'comparable with the exhaustive S0/S1 protocol.')


def rd(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def f(x, n=2):
    if x in (None, '', 'None'):
        return '—'
    return f'{float(x):,.{n}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def md(head, rows):
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows])


def build(s2, s1):
    A2 = S10 / 'runs' / s2 / 'analysis'; A1 = S10 / 'runs' / s1 / 'analysis'
    man = json.loads((S10 / 'runs' / s2 / 'RUN.json').read_text()); an = json.loads((A2 / 'ANALYSIS.json').read_text())
    agg = rd(A2 / 'AGGREGATE.csv'); con = rd(A2 / 'CONTRASTS.csv'); cls = rd(A2 / 'CLASS_TABLE.csv'); win = rd(A2 / 'WINDOWS.csv')
    sto = rd(A2 / 'STORAGE.csv') if (A2 / 'STORAGE.csv').exists() else []
    cls1 = {(r['alias'], r['query_class']): r for r in rd(A1 / 'CLASS_TABLE.csv')}
    agg1 = {(r['alias'], r['cohort']): r for r in rd(A1 / 'AGGREGATE.csv')}
    fz = json.loads((S10 / 'PROTOCOL_TSBS_DL_FREEZE.json').read_text()); fzh = L.sha(S10 / 'PROTOCOL_TSBS_DL_FREEZE.json')
    # growth S1 -> S2 (CML per class; lower bound when S2 is censored)
    growth = []
    for r in cls:
        p = cls1.get((r['alias'], r['query_class']))
        if p and p['CML_s'] and r['CML_s']:
            growth.append({'protocol_version': 'TSBS-DL-1.0', 'machine_id': 'A', 'deviation_ids': man['deviation_ids'], 'alias': r['alias'],
                           'query_class': r['query_class'], 'full_population': r['full_population'], 'CML_S1_s': p['CML_s'], 'CML_S2_s': r['CML_s'],
                           'growth_S2_over_S1': float(r['CML_s']) / float(p['CML_s']), 'TR_S2': r['TR'],
                           'lower_bound': float(r['TR']) > 0})
    if growth:
        with (A2 / 'GROWTH_S1_S2.csv').open('w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(growth[0])); w.writeheader(); w.writerows(growth)
    reps_valid = sum(1 for w in win if w['status'] == 'VALID'); disc = [w for w in win if w['status'] != 'VALID']
    n_ok = sum(int(w.get('n_completed_correct') or 0) for w in win if w['status'] == 'VALID')
    n_bad = sum(int(w.get('n_incorrect') or 0) for w in win if w['status'] == 'VALID')
    n_to = sum(int(w.get('n_timeout') or 0) for w in win if w['status'] == 'VALID')
    n_err = sum(int(w.get('n_error') or 0) + int(w.get('n_infra_failure') or 0) for w in win if w['status'] == 'VALID')

    def agg_table(c):
        rows = []
        for r in sorted((x for x in agg if x['cohort'] == c), key=lambda x: an['r4_order'][c].index(x['alias']) if x['alias'] in an['r4_order'][c] else 99):
            p = agg1.get((r['alias'], c))
            rows.append([r['alias'], f(r['QCR_u'], 1), f(r['TR_u'], 1), f(r['ERR_u'], 1), f(r['CML_u_s'], 3),
                         f"[{f(r['CML_u_t95_lo_s'], 3)}; {f(r['CML_u_t95_hi_s'], 3)}]", f(r['p95_capped_s'], 2) + (' (cens.)' if r['p95_censored'] == 'True' else ''),
                         f(r['p99_capped_s'], 2) + (' (cens.)' if r['p99_censored'] == 'True' else ''), f(p['CML_u_s'], 3) if p else '—'])
        return md(['variante', 'QCR %', 'TR %', 'erros %', 'CML s', 'IC t 95 % (rep.)', 'p95 limitado s', 'p99 limitado s', 'CML S1 (piloto) s'], rows)

    def con_table(c):
        return md(['a', 'b', 'razão CML a/b', 'IC 95 % (bootstrap por repetição)', 'ΔQCR pp', 'piso A/A', 'veredito'],
                  [[r['a'], r['b'], f(r['CML_ratio'], 3), f"[{f(r['ci95_lo'], 3)}; {f(r['ci95_hi'], 3)}]", f(r['QCR_diff_pp'], 1),
                    f(r['aa_floor_pct'], 1) + ' %', r['verdict']] for r in con if r['cohort'] == c and r['role'] != 'vs_best_in_subset'])

    def cls_table(c):
        rows = []
        for q in sorted({r['query_class'] for r in cls if r['cohort'] == c}):
            rs = {r['alias']: r for r in cls if r['query_class'] == q}
            rows.append([q + (' *' if rs['H1']['full_population'] == 'True' else '')] +
                        [f"{f(rs[a]['CML_s'], 2)} / {f(rs[a]['TR'], 0)}" for a in ('H1', 'H5', 'Raw', 'B')])
        return md(['classe (* = população inteira)', 'H1 CML s / TR %', 'H5', 'Raw', 'B'], rows)

    gtab = md(['variante', 'classes pop. inteira: crescimento CML mediano S1→S2', 'classes de subconjunto: mediano', 'classes com censura em S2'],
              [[a, f(sorted(g['growth_S2_over_S1'] for g in growth if g['alias'] == a and g['full_population'] == 'True')[len([1 for g in growth if g['alias'] == a and g['full_population'] == 'True']) // 2], 2) + '×',
                f(sorted(g['growth_S2_over_S1'] for g in growth if g['alias'] == a and g['full_population'] != 'True')[len([1 for g in growth if g['alias'] == a and g['full_population'] != 'True']) // 2], 2) + '×',
                sum(1 for g in growth if g['alias'] == a and g['lower_bound'])] for a in ('H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B', 'H1-AA')]) if growth else '(sem dados)'
    stab = md(['variante', 'bytes vivos (3 réplicas)', 'du (3 réplicas)', 'tabelas', 'maior partição (bytes)', 'escritas'],
              [[r['alias'], f(r['live_bytes'], 0), f(r['du_bytes_3_replicas'], 0), r['tables'], f(r['max_partition_bytes'], 0), f(r['writes'], 0)] for r in sto])
    subrel = an['subset_relative']
    dev_table = md(['ID', 'Mudança', 'Natureza', 'Aplica-se a este S2'], [list(r) for r in DEV_ROWS])
    timers = {k: sum(float(w.get(k) or 0) for w in win) / 3600 for k in ('cold_restart', 'warmup', 'timed_rounds', 'drain_total', 'oracle_check', 'window')}
    load = L.jload(S10 / 'load_S2/LOAD.json', {})
    load_h = sum(v.get('seconds_load_plus_validation', 0) for v in load.get('keyspaces', {}).values()) / 3600
    interruptions = L.jload(S10 / 'runs' / s2 / 'INTERRUPTIONS.json', [])

    rep = f"""# STEP 10 — TSBS S2 sob deadline lógico (TSBS-DL-1.0, máquina A)

> Todos os números deste relatório são **TSBS-DL-1.0, máquina A** e não são diretamente comparáveis com o protocolo exaustivo
> de S0/S1 (Step 7). Freeze: `PROTOCOL_TSBS_DL_FREEZE.json` (SHA-256 `{fzh[:16]}…`), congelado antes de qualquer medição S2.
> Nada foi commitado nem enviado ao GitHub.

## Protocolo e desvios em relação ao Step 7

{dev_table}

Justificativas: `PROTOCOL_DEVIATIONS.md`. Inalterados em relação ao Step 7: cluster (3 nós, RF3, LOCAL_QUORUM, imagem 4.1.12
fixada por digest, swap 0), adaptador do Step 5, reinício a frio e gate de flush por repetição, guarda de isolamento e de
infraestrutura (swap, OOM, pausa de JVM > 5 s, nós UN, compactação em qualquer keyspace), QueryPlans e rotas V3 congelados,
agenda contrabalanceada com semente, carregador do Step 6 com validação exaustiva, 5 repetições.

**Regras pré-declaradas aplicadas:** R1 → deadline **{f(fz['deadline']['seconds'], 0)} s** (projeção ×100 do S3: 8/12 classes de
população inteira com TR > 50 % para todas as variantes; ×10 do S2: 3/12; confirmado no piloto); R2 → 6 rodadas (critério não
atingido, limitação declarada); R4 → QCR primeiro, CML como desempate (regra nova, não é o ranking original); R6 → nenhum
timeout imputado ou ajustado.

## 1. Execução

- Repetições válidas: **{reps_valid}/5**; janelas descartadas pela guarda: {len(disc)}; interrupções: {len(interruptions)} (`INTERRUPTIONS.json`).
- Consultas cronometradas válidas: {n_ok + n_bad + n_to + n_err} = {n_ok} corretas + {n_bad} incorretas + {n_to} timeouts + {n_err} erros/infra.
- Tempo (h): carga + validação exaustiva {f(load_h, 2)}; reinícios a frio {f(timers['cold_restart'], 2)}; aquecimento {f(timers['warmup'], 2)};
  rodadas cronometradas {f(timers['timed_rounds'], 2)}; drenagem (fora da latência) {f(timers['drain_total'], 2)}; conferência do oráculo {f(timers['oracle_check'], 2)}.
- Preflight: `manifests/PREFLIGHT_S2.json` (swap 0 no cgroup, digest, disco, nós UN). Monitor: `monitor/index.html`.

## 2. Correção (D8)

Toda resposta concluída (aquecimento incluído) foi conferida depois da janela contra o oráculo em lotes, independente do Cassandra:
**{n_bad} incorretas**. Respostas parciais nunca contam como sucesso; timeouts e erros não têm resposta validada.

## 3. Resultados agregados (pesos uniformes das 16 classes; ordem R4)

**Coorte natural (principal):**

{agg_table('natural')}

**Coorte alinhada (complementar):**

{agg_table('aligned')}

QCR = % de consultas corretas dentro do prazo; TR = % censuradas; CML = média de min(t, {f(fz['deadline']['seconds'], 0)} s); "cens." = o
percentil atingiu o deadline e o valor real não é identificado. IC t sobre as 5 repetições (D12).

## 4. Por classe (CML s / TR %)

Coorte natural:

{cls_table('natural')}

Coorte alinhada:

{cls_table('aligned')}

Tabela completa (8 variantes × 32 classes, com p50/p95/p99 limitados): `runs/{s2}/analysis/CLASS_TABLE.csv`.

## 5. Crescimento S1 → S2 (piloto S1 e S2, mesmo protocolo e máquina)

{gtab}

Quando há censura em S2, o crescimento é um **limite inferior**. Detalhe: `runs/{s2}/analysis/GROWTH_S1_S2.csv`.

## 6. Comparação com B e Raw (bootstrap pareado por repetição)

Natural:

{con_table('natural')}

Alinhada:

{con_table('aligned')}

## 7. Métricas relativas ao subconjunto (escopo explícito; sem regret global)

- **Natural:** melhor do subconjunto pela R4 = {subrel['natural']['best_in_subset_R4']}; melhor membro do HBench = {subrel['natural']['best_HBench_member_R4']};
  CML de H1 relativa ao melhor do subconjunto = {f(100 * (subrel['natural']['H1_CML_relative_to_best_in_subset'] or 0), 1)} %;
  empatados com o melhor (piso A/A {f(an['aa_floor_pct']['natural'], 1)} %): {', '.join(subrel['natural']['tie_set_with_best'])}.
- **Alinhada:** melhor do subconjunto = {subrel['aligned']['best_in_subset_R4']}; melhor membro do HBench = {subrel['aligned']['best_HBench_member_R4']};
  CML de H1 relativa ao melhor = {f(100 * (subrel['aligned']['H1_CML_relative_to_best_in_subset'] or 0), 1)} %;
  empatados (piso A/A {f(an['aa_floor_pct']['aligned'], 1)} %): {', '.join(subrel['aligned']['tie_set_with_best'])}.

Estas métricas valem só para as 8 variantes medidas (D2): não identificam o melhor do espaço de projeto inteiro.

## 8. Armazenamento (após carga e flush)

{stab}

## 9. Limitações

- Subconjunto de variantes (D2) e 6 rodadas (D3) com R2 não atingido: a ordem dentro da coorte natural (plana) não é identificável.
- Deadline de {f(fz['deadline']['seconds'], 0)} s escolhido pela regra R1 pré-declarada, não por padrão do benchmark; CML mede desempenho sob orçamento,
  não latência irrestrita; percentis censurados não identificam o valor real.
- Drenagem após timeouts acontece fora da latência, mas dentro da duração da campanha; o cancelamento no servidor não é garantido
  pelo driver (a drenagem espera o ReadStage ocioso nos 3 nós).
- Host único com 3 contêineres (herdado do Step 5); page cache não é descartado entre repetições.
"""
    (S10 / 'STEP10_TSBS_S2_REPORT.md').write_text(rep)
    devmd = '# PROTOCOL_DEVIATIONS — TSBS-DL-1.0 (máquina A, S2)\n\n' + dev_table + '\n\n## Justificativas\n\n' + '\n'.join(
        f'- **{k}:** {v}' for k, v in JUST.items()) + '\n\nOs desvios D4–D7 pertencem ao protocolo TPCX-DL-1.0 (máquinas B e D); D10 aplica-se ao S3 (máquina C).\n'
    (S10 / 'PROTOCOL_DEVIATIONS.md').write_text(devmd)
    tab = f"""# TABLES_FOR_ARTICLE — TSBS S2 (TSBS-DL-1.0, máquina A)

## Tabela A — TSBS S2, coorte natural

{agg_table('natural')}

## Tabela B — TSBS S2, coorte alinhada

{agg_table('aligned')}

## Tabela C — crescimento S1 → S2

{gtab}

**Nota (PT):** {NOTE_PT}

**Note (EN):** {NOTE_EN}

**Parágrafo de método (PT).** Para tornar viáveis as escalas maiores, adotamos um protocolo com deadline lógico fixo de
{f(fz['deadline']['seconds'], 0)} s por consulta TSBS, aplicado uniformemente a todas as configurações e imposto sobre o QueryPlan inteiro
(chamadas CQL, páginas, retries e processamento no cliente), e não sobre statements individuais. Consultas que atingem o prazo
são observações censuradas à direita (D1). Medimos 8 variantes (D2), com 6 rodadas em S2 (D3), uma rodada de aquecimento sob o
deadline (D9), oráculo em lotes pré-calculado e conferência de todas as respostas após a janela (D8), e inferência no nível da
repetição (D12). O S2 foi medido na máquina do Step 7; o S3, numa réplica com a mesma imagem e configuração (D11), só na coorte
natural (D10). Os desvios D4–D7 aplicam-se ao TPCx. Relatamos QCR, TR, CML e quantis limitados; a ordem sob orçamento usa QCR e
depois CML (R4) e não estabelece regret global.

**Method paragraph (EN).** To make the larger scales feasible, we used a bounded protocol with a fixed end-to-end logical deadline
of {f(fz['deadline']['seconds'], 0)} s per TSBS query, applied uniformly to every configuration and enforced over the whole QueryPlan (CQL
statements, pages, retries and client-side processing) rather than per statement. Queries reaching the deadline are recorded as
right-censored observations (D1). We measured 8 variants (D2) with 6 rounds at S2 (D3), one warm-up round under the deadline (D9),
a precomputed batch oracle with post-window validation of every answer (D8), and repetition-level inference (D12). S2 ran on the
Step 7 machine; S3 ran on a replica with the same image and configuration (D11), natural cohort only (D10). Deviations D4–D7
apply to TPCx. We report QCR, TR, CML and capped quantiles; the ordering under budget uses QCR, then CML (R4), and does not
establish global regret.
"""
    (S10 / 'TABLES_FOR_ARTICLE.md').write_text(tab)
    print('reports written')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--s2', required=True); ap.add_argument('--s1', required=True)
    a = ap.parse_args(); build(a.s2, a.s1)
