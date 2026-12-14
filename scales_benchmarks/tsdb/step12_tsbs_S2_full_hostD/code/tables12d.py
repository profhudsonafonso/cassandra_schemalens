"""Step 12-E (D): Markdown tables (PT/EN notes) from analysis/*.csv + ANALYSIS.json -> TABLES_S2.md. No new computation."""
import csv, json
from pathlib import Path
S12 = Path(__file__).resolve().parent.parent; AN = S12 / 'analysis'
R = json.loads((AN / 'ANALYSIS.json').read_text())
rd = lambda p: list(csv.DictReader(open(AN / p)))
agg = rd('AGGREGATE.csv'); rank = {(r['cohort'], r['alias']): r for r in rd('RANKING_R4.csv')}
sto = json.loads((S12 / 'STORAGE_S2.json').read_text())['variants']; lt = json.loads((S12 / 'LOAD_TIMES.json').read_text())['variants']
L = ['# TSBS S2 (máquina D, TSBS-DL-1.2) — tabelas', '',
     f"Campanha S2_full_D: {R['windows']['valid']} janelas válidas, {R['windows']['incorrect_total']} respostas incorretas, "
     f"{R['windows']['timeouts_total']} timeouts (censurados no deadline de 60 s). Análise principal: rodadas 1–6, 26 variantes. "
     f"Código de análise sha256 {R['analysis_code_sha256'][:12]}…; freeze {R['freeze_sha256'][:12]}….", '']
for c in ('natural', 'aligned'):
    L += [f'## Tabela S2-{c[0].upper()}: universo completo, coorte {c} (rodadas 1–6)', '',
          '| R4 | Variante | HBench | QCR_u (%) | TR_u (%) | CML_u (s) | IC t95 CML (s) | razão vs melhor [IC95] | empate c/ melhor | armaz. vivo (MB) | carga (s) |',
          '|---:|---|:-:|---:|---:|---:|---|---|:-:|---:|---:|']
    rows = sorted([r for r in agg if r['cohort'] == c], key=lambda r: int(rank[(c, r['alias'])]['rank_R4']) if (c, r['alias']) in rank else 99)
    for r in rows:
        k = rank.get((c, r['alias'])); lab = r['variant']
        rr = f"{float(k['CML_ratio_vs_best']):.3f} [{float(k['ci95_lo']):.3f}, {float(k['ci95_hi']):.3f}]" if k and k['CML_ratio_vs_best'] else ('melhor' if k else '—')
        L.append(f"| {k['rank_R4'] if k else 'fora¹'} | {r['alias']} | {r['hbench_rank'] or ''} | {float(r['QCR_u']):.1f} | {float(r['TR_u']):.1f} | "
                 f"{float(r['CML_u_s']):.3f} | {float(r['CML_u_t95_lo_s']):.3f}–{float(r['CML_u_t95_hi_s']):.3f} | {rr} | "
                 f"{'sim' if k and k['in_tie_set'] == 'True' else ('' if k else '—')} | {sto[lab]['live_bytes']/1e6:.1f} | {lt[lab]['load_seconds']:.1f} |")
    b = R['R9'][c]
    L += ['', f"Piso A/A (H1 × H1-AA): {b['aa_floor_pct']:.2f} %. Melhor: {b['best']}; melhor membro HBench: {b['best_hbench_member_R4']}; "
          f"regret {b['regret_primary_pct']:.2f} %; Ibest {b['Ibest']}; Ibest(A/A) {b['Ibest_AA']}; Inear {b['Inear']}; rank 1 empatado {b['rank1_tied']}; top-3 {b['top3']}.",
          '¹ B e H1-AA ficam fora do espaço viável (Step 8). / B and H1-AA are outside the viable space.', '']
L += ['## Tabela S2-P: frentes de Pareto (R10)', '', '| Coorte | Objetivos | Frente estrita | HBench na estrita | Frente ε | HBench na ε |', '|---|---|---|---|---|---|']
for c, p in R['R10'].items():
    for k, v in p.items():
        L.append(f"| {c} | {', '.join(v['objectives'])} | {', '.join(v['strict_front'])} | {', '.join(v['hbench_on_strict']) or '—'} | {', '.join(v['eps_front'])} | {', '.join(v['hbench_on_eps']) or '—'} |")
L += ['', 'ε = (piso A/A da coorte, 0,02, 0,0496). Escrita = segundos de carga em D (um só carregador; a calibração por Raw não muda a ordem). / Write = load seconds on D.', '']
L += ['## Tabela S2-R8: validação do número de rodadas (8 variantes do Step 10)', '', '| Coorte | Rodadas | τ-b vs 1–12 | mesmo empate c/ melhor | máx. |CML_k/CML_12 − 1| (%) | piso A/A Step 10 (%) | rótulo |', '|---|---|---:|:-:|---:|---:|---|']
for c, x in R['R8'].items():
    for k, v in x['k'].items():
        L.append(f"| {c} | 1–{k} | {v['tau_b']:.3f} | {'sim' if v['same_tie_set'] else 'não'} | {v['max_abs_dev_pct']:.2f} | {x['step10_aa_floor_pct']:.2f} | {v['label']} |")
L += ['', '## Tabela S2-AxD: replicação entre máquinas (Step 10 S2 em A × Step 12 S2 em D, rodadas 1–6)', '',
      '| Coorte | Variante | CML A (s) | CML D (s) | D/A [IC95 bootstrap não pareado] |', '|---|---|---:|---:|---|']
for r in rd('REPLICATION_A_x_D.csv'):
    L.append(f"| {r['cohort']} | {r['alias']} | {float(r['CML_u_s_A']):.3f} | {float(r['CML_u_s_D']):.3f} | {float(r['ratio_D_over_A']):.3f} [{float(r['ci95_lo']):.3f}, {float(r['ci95_hi']):.3f}] |")
L += ['']
for c, v in R['R7_replication_A_x_D'].items():
    L.append(f"- {c}: média geométrica D/A {v['geomean_ratio_D_over_A']:.3f}; τ-b {v['kendall_tau_b']:.3f}; melhor igual {v['same_best']}; "
             f"empate D {v['tie_set_D']} × A {v['tie_set_A']}")
(S12 / 'TABLES_S2.md').write_text('\n'.join(L) + '\n')
print('\n'.join(L[:60]))
