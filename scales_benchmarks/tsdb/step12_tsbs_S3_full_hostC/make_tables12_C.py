#!/usr/bin/env python3
"""Step 12 TSBS S3 (machine C): build TABLES_FOR_ARTICLE.md from analysis/*.csv (read-only on the analysis)."""
import csv, json
from pathlib import Path

S = Path(__file__).resolve().parent
A = S / 'analysis'
LABEL = 'TSBS-DL-1.1 · máquina C · coortes natural+alinhada · desvios D1;D2*;D3;D8;D9;D11;D12;D13;D15;D16;D17'
NOTE_PT = ('Medido sob o protocolo de deadline limitado (TSBS-DL-1.1; desvios D1, D2*, D3, D8, D9, D11–D13, D15–D17; '
           'universo completo, S3 nas duas coortes); não diretamente comparável com o protocolo exaustivo de S0/S1.')
NOTE_EN = ('Measured under the bounded-deadline protocol (TSBS-DL-1.1; deviations D1, D2*, D3, D8, D9, D11–D13, D15–D17; '
           'full universe, S3 in both cohorts); not directly comparable with the exhaustive S0/S1 protocol.')
COH = {'natural': 'natural', 'aligned': 'alinhada'}


def rd(n):
    return list(csv.DictReader(open(A / n)))


def f(x, d=3):
    return '' if x in ('', None) else f'{float(x):.{d}f}'


an = json.load(open(A / 'ANALYSIS.json'))
agg = rd('AGGREGATE.csv'); rk = rd('RANKING_R4.csv'); cen = rd('CENSORING_BY_CLASS.csv')
par = rd('PARETO_OBJECTIVES.csv'); d16 = rd('D16_NATURAL_STEP10_VS_STEP12.csv'); win = rd('WINDOWS.csv')
rank_of = {(r['cohort'], r['alias']): r for r in rk}
L = [f'# TABLES_FOR_ARTICLE — TSBS S3 universo completo (máquina C, Step 12)', '',
     f'**Nota (PT):** {NOTE_PT}', '', f'**Note (EN):** {NOTE_EN}', '',
     f'Rótulo: {LABEL}. Deadline 60 s; 1 rodada de aquecimento + 3 medidas; 5 repetições válidas; 16 classes por coorte; '
     'pesos uniformes por classe. Espaço viável R4 = 24 variantes (B e H1-AA fora do ranking).', '']
foot = f'*{NOTE_PT}* / *{NOTE_EN}*'
n = 0
for c in ('natural', 'aligned'):
    n += 1
    L += [f'## Tabela {n} — Ranking R4 e métricas agregadas (S3, coorte {COH[c]})', '',
          '| rank R4 | variante | membro H | QCR (%) | TR (%) | CML (s) | IC95 CML rep (s) | razão vs melhor | IC95 razão | veredito |',
          '|---|---|---|---|---|---|---|---|---|---|']
    rows = [r for r in agg if r['cohort'] == c]
    rows.sort(key=lambda r: int(rank_of[(c, r['alias'])]['rank_R4']) if (c, r['alias']) in rank_of else 99)
    for r in rows:
        k = rank_of.get((c, r['alias']), {})
        ci = f"[{f(k.get('ci95_lo'), 4)}, {f(k.get('ci95_hi'), 4)}]" if k.get('ci95_lo') else ''
        L.append(f"| {k.get('rank_R4', '—')} | {r['alias']} | {'sim' if r['alias'].startswith('H') and r['alias'] != 'H1-AA' else ''} | "
                 f"{f(r['QCR_u'], 2)} | {f(r['TR_u'], 2)} | {f(r['CML_u_s'])} | [{f(r['CML_u_t95_lo_s'])}, {f(r['CML_u_t95_hi_s'])}] | "
                 f"{f(k.get('CML_ratio_vs_best'), 4)} | {ci} | {k.get('verdict_vs_best', 'fora do R4')} |")
    L += ['', 'TIE = veredito do analisador congelado (IC bootstrap por repetição contém 1 ou |ln razão| < piso A/A); '
          'B_FASTER = o melhor é significativamente mais rápido.', '', foot, '']

n += 1
L += [f'## Tabela {n} — Regret sob deadline e indicadores (R9)', '',
      '| coorte | melhor (R4) | melhor membro H | regret principal | regret secundário (classes sem censura) | ΔQCR (pp) | piso A/A | Ibest | Ibest (A/A) | Inear (≤5%) | rank 1 no empate | top-3 |',
      '|---|---|---|---|---|---|---|---|---|---|---|---|']
yn = lambda b: 'sim' if b else 'não'
for c in ('natural', 'aligned'):
    x = an['R9'][c]
    L.append(f"| {COH[c]} | {x['best']} | {x['best_hbench_member_R4']} | {x['regret_primary_pct']:.2f}% | "
             f"{100 * x['regret_secondary']['regret']:.2f}% ({x['regret_secondary']['n_classes']} classes) | {x['regret_QCR_diff_pp']:.1f} | "
             f"{x['aa_floor_pct']:.2f}% | {yn(x['Ibest'])} | {yn(x['Ibest_AA'])} | {yn(x['Inear'])} | {yn(x['rank1_tied'])} | {yn(x['top3'])} |")
L += ['', foot, '']

n += 1
L += [f'## Tabela {n} — Censura por classe (só classes com censura)', '',
      '| coorte | classe | variantes com censura | totalmente censuradas | TR mín (%) | TR máx (%) | TR médio (%) | tipo |', '|---|---|---|---|---|---|---|---|']
for r in cen:
    if r['censoring_class'] != 'none':
        L.append(f"| {COH[r['cohort']]} | {r['query_class']} | {r['variants_with_censoring']}/{r['variants']} | {r['variants_fully_censored']} | "
                 f"{f(r['TR_min'], 1)} | {f(r['TR_max'], 1)} | {f(r['TR_mean'], 1)} | {r['censoring_class']} |")
L += ['', 'As demais 12 classes de cada coorte não têm censura em nenhuma das 26 variantes (base do regret secundário).', '', foot, '']

n += 1
L += [f'## Tabela {n} — Objetivos do Pareto (R10)', '',
      '| coorte | variante | membro H | CML leitura (s) | armazenamento vivo (GB) | carga (s) | máquina carregadora | carga calibrada (÷ Raw) |',
      '|---|---|---|---|---|---|---|---|']
for r in par:
    L.append(f"| {COH[r['cohort']]} | {r['alias']} | {'sim' if r['in_hbench'] == 'True' else ''} | {f(r['read_CML_u_s'])} | "
             f"{int(r['storage_live_bytes']) / 1e9:.3f} | {f(r['load_seconds'], 1) or 'PENDENTE'} | {r['loader_machine']} | "
             f"{f(r['write_calibrated'], 3) or 'PENDENTE (sem Raw de B)'} |")
L += ['']
for c in ('natural', 'aligned'):
    t = an['R10'][c]['two_objectives_sensitivity']
    L.append(f"- **{COH[c]}, 2 objetivos (CML, armazenamento):** fronteira estrita {{{', '.join(t['strict_front'])}}}, "
             f"membros H {', '.join(t['hbench_on_strict']) or 'nenhum'} (retenção {100 * t['strict_retention']:.0f}%); "
             f"fronteira ε {{{', '.join(t['eps_front'])}}}, membros H {', '.join(t['hbench_on_eps']) or 'nenhum'} (retenção {100 * t['eps_retention']:.0f}%).")
    t3 = an['R10'][c]['three_objectives']
    if 'status' in t3:
        L.append(f"- **{COH[c]}, 3 objetivos (CML, armazenamento, carga calibrada):** {t3['status']}.")
    else:
        L.append(f"- **{COH[c]}, 3 objetivos (CML, armazenamento, carga calibrada; análise principal):** fronteira estrita {{{', '.join(t3['strict_front'])}}}, "
                 f"membros H {', '.join(t3['hbench_on_strict']) or 'nenhum'} (retenção {100 * t3['strict_retention']:.0f}%); "
                 f"fronteira ε {{{', '.join(t3['eps_front'])}}}, membros H {', '.join(t3['hbench_on_eps']) or 'nenhum'} (retenção {100 * t3['eps_retention']:.0f}%).")
L += ['', foot, '']

n += 1
L += [f'## Tabela {n} — Coorte natural: Step 10 × Step 12 (D16), mesma máquina C', '',
      '| variante | CML Step 10 (s) | CML Step 12 (s) | razão 12/10 | IC95 | QCR 10 (%) | QCR 12 (%) | veredito (piso Step 10) |',
      '|---|---|---|---|---|---|---|---|']
for r in d16:
    L.append(f"| {r['alias']} | {f(r['CML_u_s_step10'])} | {f(r['CML_u_s_step12'])} | {f(r['ratio_12_over_10'], 4)} | "
             f"[{f(r['ci95_lo'], 4)}, {f(r['ci95_hi'], 4)}] | {f(r['QCR_u_step10'], 2)} | {f(r['QCR_u_step12'], 2)} | {r['verdict_step10_floor']} |")
d = an['D16']
L += ['', f"Ordem R4 Step 10: {', '.join(d['r4_order_step10'])}; Step 12 (mesmo subconjunto): {', '.join(d['r4_order_step12_same_subset'])}; "
      f"τ de Kendall = {d['kendall_tau']:.3f}; mesmo melhor: {yn(d['same_best'])}.", '', foot, '']

n += 1
L += [f'## Tabela {n} — Janelas de medição', '', '| rep | tentativa | status | janela (s) | aquecimento (s) | rodadas (s) | corretas | timeouts | incorretas | guarda | infra |',
      '|---|---|---|---|---|---|---|---|---|---|---|']
for r in win:
    L.append(f"| {r['rep']} | {r['attempt']} | {r['status']} | {r['window']} | {r['warmup']} | {r['timed_rounds']} | {r['n_completed_correct']} | "
             f"{r['n_timeout']} | {r['n_incorrect']} | {r['guard_passed']} | {r['infra_passed']} |")
L += ['', foot, '']
(S / 'TABLES_FOR_ARTICLE.md').write_text('\n'.join(L) + '\n')
print('wrote', S / 'TABLES_FOR_ARTICLE.md', n, 'tables')
