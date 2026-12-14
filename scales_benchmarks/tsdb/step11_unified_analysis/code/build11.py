"""Step 11 - unified analysis (machine A, offline; Section 11 of prompts_escalas_S2_S3_v5.md, Section 9 of
SchemaLens_novo_protocolo_TPCx_TSBS.md). Reads only; writes only inside step11_unified_analysis/.

Part (1) "Exhaustive design-space evaluation": IoT S0-S3, TPCx S0-S1, TSBS S0-S1 (machine A, Step 7 protocol) with the
global regret, Ibest, Inear and Pareto retention of Step 7, and the 8D qualifications.
Part (2) "Large-scale selected-schema evaluation": TPCx S0-S3 (machines B, D; TPCX-DL-1.0) and TSBS S2-S3 (machines A, C;
TSBS-DL-1.0), subset-relative metrics only (no global regret), with the cross-machine calibrations (parity, R5).

    python build11.py      -> tables/*.csv, TABLES_FOR_ARTICLE.md, STEP11_REPORT.md, manifests/INPUTS.json
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
S11 = HERE.parent
TS = S11.parent
sys.path.insert(0, str(TS / 'step10_tsbs_deadline/code'))
import lib10 as L  # noqa: E402

S7 = TS / 'step07_performance/analysis'
A10 = TS / 'step10_tsbs_deadline'
PB = TS / 'step10_tpcx_S2_hostB'
PC = TS / 'step10_tsbs_S3_hostC'
PD = TS / 'step10_tpcx_S3_hostD'
T = S11 / 'tables'
INPUTS = {}

TPCX_ALIAS = {'h_119222012d4e': 'H1', 'h_3f1449e05468': 'H2', 'h_bdd6bbdce69f': 'h_bdd6', 'b_tpcx_logical_raw': 'baseline',
              'h_119222012d4e_aa': 'H1-AA', 'b_tpcx_logical_raw_aa': 'baseline-AA'}
TSBS_DEV = 'D1;D2;D3;D8;D9;D11;D12'
TSBS_DEV_S3 = 'D1;D2;D3;D8;D9;D10;D11;D12'


def devs(r):
    """C's frozen code omits D10 from its raw labels; D10 applies to every TSBS S3 row (C's report says so)."""
    return TSBS_DEV_S3 if r.get('scale') == 'S3' else r['deviation_ids']
TPCX_DEV = 'D1;D2;D4;D5;D6;D7;D11;D12'

NOTE = {
    'p1': ('Medido no protocolo exaustivo original (Step 7, máquina A, sem deadline); métricas globais sobre o universo '
           'medido completo; ressalvas da auditoria 8D indicadas.',
           'Measured under the original exhaustive protocol (Step 7, machine A, no deadline); global metrics over the complete '
           'measured universe; 8D audit qualifications indicated.'),
    'tpcx': ('Medido no protocolo com deadline limitado (TPCX-DL-1.0; desvios D1, D2, D4–D7, D11, D12); não diretamente '
             'comparável com o protocolo exaustivo S0/S1.',
             'Measured under the bounded-deadline protocol (TPCX-DL-1.0; deviations D1, D2, D4–D7, D11, D12); not directly '
             'comparable with the exhaustive S0/S1 protocol.'),
    'tsbs': ('Medido no protocolo com deadline limitado (TSBS-DL-1.0; desvios D1–D3, D8–D12); não diretamente comparável '
             'com o protocolo exaustivo S0/S1.',
             'Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12); not directly comparable '
             'with the exhaustive S0/S1 protocol.'),
    'both': ('Medido nos protocolos com deadline limitado (TPCX-DL-1.0 / TSBS-DL-1.0; desvios D1–D12 conforme a coluna '
             'deviation_ids); não diretamente comparável com o protocolo exaustivo S0/S1.',
             'Measured under the bounded-deadline protocols (TPCX-DL-1.0 / TSBS-DL-1.0; deviations D1–D12 as listed in '
             'deviation_ids); not directly comparable with the exhaustive S0/S1 protocol.'),
}


# ------------------------------------------------------------------ io helpers
def rd(p):
    p = Path(p); INPUTS[str(p.relative_to(TS))] = L.sha(p)
    with open(p, newline='') as f:
        return list(csv.DictReader(f))


def rj(p):
    p = Path(p); INPUTS[str(p.relative_to(TS))] = L.sha(p); return json.loads(p.read_text())


def wr(name, rows, cols=None):
    cols = cols or list(rows[0].keys())
    with open(T / name, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    return rows


def fnum(x, d=2, pct=False):
    if x in (None, '', 'nan'):
        return '—'
    v = float(x) * (100 if pct else 1)
    s = f'{v:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return s


def b(x):
    return str(x).strip().lower() in ('true', '1', 'yes')


def tau_b(r1, r2):
    """Kendall tau-b between two strict orders over their common items."""
    common = [x for x in r1 if x in r2]
    p1 = {x: i for i, x in enumerate(common)}; p2 = {x: r2.index(x) for x in common}
    c = d = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            s = (p1[common[i]] - p1[common[j]]) * (p2[common[i]] - p2[common[j]])
            c += s > 0; d += s < 0
    n = c + d
    return (c - d) / n if n else float('nan')


# ------------------------------------------------------------------ part 1
def part1():
    pres = rd(S7 / 'PRESERVATION_BY_SCALE.csv'); reg = {(r['benchmark'], r['scale']): r for r in rd(S7 / 'REGRET_BY_SCALE.csv')}
    rd(S7 / 'PARETO_BY_SCALE.csv')
    claims = rd(TS / 'step08d_scientific_audit/REVISED_SCIENTIFIC_CLAIMS.csv')
    qual = {
        'iot': 'IoT: o HBench não é mais rápido que a referência otimizada para Q8 (8D: NOT_SUPPORTED); latência estável com armazenamento ×921,6–956,5',
        'tpcx': 'TPCx: seguir só o rank analítico 1 dá regret 71,4 % (S0) / 377,1 % (S1) (8D: NOT_SUPPORTED); TPCx S2 do Step 7 = FAILED_INFRASTRUCTURE',
        'tsbs_natural': 'TSBS natural: retenção de Pareto 0 não é explicada por ruído (leitura 1,2 %, dentro do piso; armazenamento 8,1 %) (8D)',
        'tsbs_aligned': 'TSBS alinhada: membro do HBench indistinguível do melhor medido (8D: SUPPORTED_WITH_QUALIFICATION)',
    }
    # Step 7's `top1_within_noise` is "HBench rank 1 is tied with the best" (rank-1 criterion), NOT "best is in HBench".
    # Best-inclusion criteria come from the Step 8 independent recomputation (PRESERVATION_AUDIT.csv), checked against Step 7 here.
    aud = {(r['scenario'], r['scale']): r for r in rd(TS / 'step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv')}
    rows = []
    for r in pres:
        if '->' in r['scale']:
            continue
        g = reg[(r['benchmark'], r['scale'])]; a8 = aud[(r['benchmark'], r['scale'])]
        assert abs(float(a8['regret']) - float(r['regret'])) < 1e-9 and a8['near_best_5pct'] == r['near_best_5pct'] \
            and a8['rank1_within_noise'] == r['top1_within_noise'] and a8['measured_best'] == r['measured_best'], (r['benchmark'], r['scale'])
        assert (a8['strict_best_inclusion'] == 'True') == (float(r['regret']) == 0.0), (r['benchmark'], r['scale'])
        rows.append({'protocol_version': 'STEP7-EXHAUSTIVE', 'machine_id': 'A', 'deviation_ids': '—', 'benchmark': r['benchmark'],
                     'scale': r['scale'], 'universe_size': r['space_size'], 'hbench_size': r['hbench_size'],
                     'DSR': r['DSR_design_space_reduction'], 'measured_best': r['measured_best'],
                     'regret_pct': float(r['regret']) * 100, 'Ibest_strict': a8['strict_best_inclusion'],
                     'Ibest_AA_tie': a8['noise_equivalent_best_inclusion'], 'rank1_within_noise': r['top1_within_noise'],
                     'Inear_5pct': r['near_best_5pct'], 'pareto_retention': r['pareto_retention'], 'aa_noise_floor_pct': r['noise_floor_pct'],
                     'tied_with_best_n': len(g['tied_with_best'].split(';')), 'coverage': r['coverage'], 'qualification_8D': qual[r['benchmark']]})
    wr('P1_EXHAUSTIVE_DESIGN_SPACE.csv', rows)
    trans = [{'benchmark': r['benchmark'], 'transition': r['scale'], 'best_identity_preserved': r['best_identity_preserved']}
             for r in pres if '->' in r['scale']]
    wr('P1_BEST_IDENTITY_ACROSS_SCALES.csv', trans)
    return rows, trans, claims


# ------------------------------------------------------------------ part 2: TPCx
def tpcx():
    out = []
    for r in rd(PB / 'analysis/SUMMARY_BY_SCALE_VARIANT.csv'):
        out.append({'protocol_version': r['protocol_version'], 'machine_id': 'B', 'deviation_ids': r['deviation_ids'], 'benchmark': 'tpcx',
                    'scale': r['scale'], 'variant': r['variant'], 'alias': TPCX_ALIAS.get(r['variant'], r['label']), 'N': r['reads'],
                    'QCR_pct': r['QCR_pct'], 'TR_pct': r['TR_pct'], 'ERR_pct': r['error_pct'], 'IR_pct': r['incorrect_pct'],
                    'CML_ms': r['CML_rep_mean_ms'], 'CML_t95_lo_ms': r['CML_rep_ci95_lo'], 'CML_t95_hi_ms': r['CML_rep_ci95_hi'],
                    'p50_capped_ms': r['p50_capped_ms'], 'p95_capped_ms': r['p95_capped_ms'], 'p99_capped_ms': r['p99_capped_ms'],
                    'censored_p99': r['p99_censored'], 'ingest_ev_s': r['ingest_ev_s_mean'], 'storage_live_MB_per_node': r['storage_live_MB_mean'],
                    'largest_partition_MB': float(r['partition_max_bytes']) / 1e6 if r['partition_max_bytes'] else ''})
    for r in rd(PD / 'analysis/tables/T1_METRICS_BY_SCALE_VARIANT.csv'):
        out.append({'protocol_version': r['protocol_version'], 'machine_id': 'D', 'deviation_ids': r['deviation_ids'], 'benchmark': 'tpcx',
                    'scale': r['scale'], 'variant': r['variant'], 'alias': TPCX_ALIAS.get(r['variant'], r['alias']), 'N': r['N_reads'],
                    'QCR_pct': r['QCR_pct'], 'TR_pct': r['TR_pct'], 'ERR_pct': r['error_pct'], 'IR_pct': r['incorrect_pct'],
                    'CML_ms': r['CML_rep_mean_ms'], 'CML_t95_lo_ms': r['CML_rep_ci95_lo'], 'CML_t95_hi_ms': r['CML_rep_ci95_hi'],
                    'p50_capped_ms': r['p50_capped_ms'], 'p95_capped_ms': r['p95_capped_ms'], 'p99_capped_ms': r['p99_capped_ms'],
                    'censored_p99': r['p99_censored'], 'ingest_ev_s': r['ingest_ev_s_mean'],
                    'storage_live_MB_per_node': float(r['storage_live_bytes_mean_end_of_run']) / 1e6,
                    'largest_partition_MB': float(r['largest_partition_bytes_end_of_run_max']) / 1e6})
    wr('P2_TPCX_METRICS.csv', out)
    # subset-relative / R4 / tie sets
    sub = []
    for r in rd(PB / 'analysis/SUBSET_RELATIVE.csv'):
        sub.append({'protocol_version': r['protocol_version'], 'machine_id': 'B', 'deviation_ids': r['deviation_ids'], 'benchmark': 'tpcx',
                    'cohort': '', 'scale': r['scale'], 'alias': TPCX_ALIAS.get(r['variant'], r['label']), 'R4_position': r['R4_position'],
                    'in_tie_set_of_best': r['in_tie_set'], 'CML_over_subset_best': r['CML_over_subset_best']})
    for r in rd(PD / 'analysis/tables/T5_SUBSET_RELATIVE.csv'):
        sub.append({'protocol_version': r['protocol_version'], 'machine_id': 'D', 'deviation_ids': r['deviation_ids'], 'benchmark': 'tpcx',
                    'cohort': '', 'scale': r['scale'], 'alias': TPCX_ALIAS.get(r['variant'], r['alias']), 'R4_position': r['rank_R4_in_subset'],
                    'in_tie_set_of_best': r['in_tie_set_of_best'], 'CML_over_subset_best': r['CML_rel_to_subset_best']})
    floors = {('B', r['scale']): r['floor_B_pct'] for r in rd(PB / 'analysis/AA_FLOOR.csv')}
    for r in rd(PD / 'analysis/tables/T5_SUBSET_RELATIVE.csv'):
        floors[('D', r['scale'])] = r['AA_floor_pct']
    # telemetry
    tel = []
    for r in rd(PB / 'analysis/MAINTENANCE_TELEMETRY.csv'):
        tel.append({'protocol_version': r['protocol_version'], 'machine_id': 'B', 'deviation_ids': r['deviation_ids'], 'scale': r['scale'],
                    'alias': TPCX_ALIAS.get(r['variant'], r['label']), 'windows_with_compaction': r['runs_with_compaction'],
                    'windows': int(r['runs_with_compaction']) + int(r['runs_without']), 'compactions_per_window': float(r['compactions_measured_ks']),
                    'flushes_per_window': float(r['flushes_measured_ks']), 'cpu_s_nodes_per_window': r['cpu_seconds'], 'gc_pause_max_ms': r['gc_pause_max_ms'],
                    'swap_max': r['swap_current_max'], 'window_s': r['window_s']})
    for r in rd(PD / 'analysis/tables/T2_MAINTENANCE_TELEMETRY.csv'):
        w = int(r['windows'])
        tel.append({'protocol_version': r['protocol_version'], 'machine_id': 'D', 'deviation_ids': r['deviation_ids'], 'scale': r['scale'],
                    'alias': TPCX_ALIAS.get(r['variant'], r['alias']), 'windows_with_compaction': r['windows_with_compaction_active'], 'windows': w,
                    'compactions_per_window': float(r['compactions_measured_ks_total']) / w, 'flushes_per_window': float(r['flushes_measured_ks_total']) / w,
                    'cpu_s_nodes_per_window': r['cpu_seconds_nodes_per_window_mean'], 'gc_pause_max_ms': r['gc_pause_max_ms'],
                    'swap_max': r['swap_current_max'], 'window_s': r['window_seconds_mean']})
    wr('P2_TPCX_MAINTENANCE.csv', tel)
    # calibration
    cal = []
    cb = rj(PB / 'calibration/CALIBRATION_R5.json'); cd = rj(PD / 'calibration/CALIBRATION_R5_D.json')
    for s in ('S0', 'S1'):
        x = cb[s]
        cal.append({'protocol_version': 'TPCX-DL-1.0', 'machine_id': 'B', 'deviation_ids': TPCX_DEV, 'benchmark': 'tpcx', 'scale': s,
                    'pair': 'B vs A (Step 7)', 'kendall_tau_b': x['kendall_tau_b'], 'tie_set_this': ', '.join(sorted(TPCX_ALIAS[v] for v in x['tie_set_B'])),
                    'tie_set_reference': ', '.join(sorted(TPCX_ALIAS[v] for v in x['tie_set_A'])),
                    'cml_ratio_median': med([v['ratio_B_over_A'] for k, v in x['per_variant'].items() if not k.endswith('_aa')]),
                    'aa_floor_this_pct': x['floor_B_pct'], 'aa_floor_reference_pct': x['floor_A_pct']})
        y = cd[s]
        for ref, key, ts_, fl in (('B', 'kendall_tau_b_D_vs_B', 'tie_set_B', 'floor_B_pct'), ('A (Step 7)', 'kendall_tau_b_D_vs_A', 'tie_set_A', 'floor_A_pct')):
            rk = 'ratio_D_over_B' if ref == 'B' else 'ratio_D_over_A'
            cal.append({'protocol_version': 'TPCX-DL-1.0', 'machine_id': 'D', 'deviation_ids': TPCX_DEV, 'benchmark': 'tpcx', 'scale': s,
                        'pair': f'D vs {ref}', 'kendall_tau_b': y[key], 'tie_set_this': ', '.join(sorted(TPCX_ALIAS[v] for v in y['tie_set_D'])),
                        'tie_set_reference': ', '.join(sorted(TPCX_ALIAS[v] for v in y[ts_])),
                        'cml_ratio_median': med([v[rk] for k, v in y['per_variant'].items() if not k.endswith('_aa')]),
                        'aa_floor_this_pct': y['floor_D_pct'], 'aa_floor_reference_pct': y[fl]})
    return out, sub, floors, tel, cal


def med(xs):
    xs = sorted(float(x) for x in xs if x not in (None, ''))
    n = len(xs)
    return (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2) if n else ''


# ------------------------------------------------------------------ part 2: TSBS
def find_c():
    """Machine C package (TSBS S3, natural cohort): AGGREGATE.csv of the S3 run and of the S1 calibration pilot."""
    if not PC.exists():
        return None, None, None
    s3 = s1 = an = None
    for p in sorted(PC.rglob('AGGREGATE.csv')):
        rows = rd(p)
        if rows and rows[0]['scale'] == 'S3':
            s3 = rows; an = p.parent
        elif rows and rows[0]['scale'] == 'S1' and rows[0].get('machine_id') == 'C':
            s1 = rows
    return s3, s1, an


def tsbs():
    agg = rd(A10 / 'runs/S2/analysis/AGGREGATE.csv'); pil = rd(A10 / 'runs/pilot_S1/analysis/AGGREGATE.csv')
    anA = rj(A10 / 'runs/S2/analysis/ANALYSIS.json')
    c3, c1, anC = find_c()
    rows = []

    def add(r, machine):
        rows.append({'protocol_version': r['protocol_version'], 'machine_id': machine, 'deviation_ids': devs(r), 'benchmark': 'tsbs',
                     'scale': r['scale'], 'cohort': r['cohort'], 'variant': r['variant'], 'alias': r['alias'], 'N': r['N'],
                     'QCR_pct': r['QCR_u'], 'TR_pct': r['TR_u'], 'ERR_pct': r['ERR_u'], 'IR_pct': r['IR_pooled'],
                     'CML_s': r['CML_u_rep_mean_s'], 'CML_t95_lo_s': r['CML_u_t95_lo_s'], 'CML_t95_hi_s': r['CML_u_t95_hi_s'],
                     'p50_capped_s': r['p50_capped_s'], 'p95_capped_s': r['p95_capped_s'], 'p99_capped_s': r['p99_capped_s'],
                     'p95_censored': r['p95_censored'], 'p99_censored': r['p99_censored']})
    for r in pil:
        add(r, 'A')
    for r in agg:
        add(r, 'A')
    for r in (c1 or []):
        add(r, 'C')
    for r in (c3 or []):
        add(r, 'C')
    wr('P2_TSBS_METRICS.csv', rows)
    sub = []
    for coh, order in anA['r4_order'].items():
        ties = anA['subset_relative'][coh]['tie_set_with_best']
        best = {r['alias']: float(r['CML_u_rep_mean_s']) for r in agg if r['cohort'] == coh}
        for i, a in enumerate(order, 1):
            sub.append({'protocol_version': 'TSBS-DL-1.0', 'machine_id': 'A', 'deviation_ids': TSBS_DEV, 'benchmark': 'tsbs', 'cohort': coh,
                        'scale': 'S2', 'alias': a, 'R4_position': i, 'in_tie_set_of_best': a in ties,
                        'CML_over_subset_best': best[a] / best[order[0]]})
    floors = {('A', 'S2', c): v for c, v in anA['aa_floor_pct'].items()}
    if anC is not None:
        aC = rj(anC / 'ANALYSIS.json'); g3 = {r['alias']: float(r['CML_u_rep_mean_s']) for r in c3 if r['cohort'] == 'natural'}
        for coh, order in aC['r4_order'].items():
            ties = aC['subset_relative'][coh]['tie_set_with_best']
            for i, a in enumerate(order, 1):
                sub.append({'protocol_version': 'TSBS-DL-1.0', 'machine_id': 'C', 'deviation_ids': TSBS_DEV_S3, 'benchmark': 'tsbs', 'cohort': coh,
                            'scale': 'S3', 'alias': a, 'R4_position': i, 'in_tie_set_of_best': a in ties,
                            'CML_over_subset_best': g3[a] / g3[order[0]] if coh == 'natural' else ''})
        for c, v in aC['aa_floor_pct'].items():
            floors[('C', 'S3', c)] = v
    # calibration C vs A on the S1 pilot (R5) + growth S1 -> S2 (A) -> S3 (C)
    cal = []; growth = []
    pa = {(r['cohort'], r['alias']): float(r['CML_u_rep_mean_s']) for r in pil}
    s2 = {(r['cohort'], r['alias']): r for r in agg}
    ratio_c = {}
    if c1:
        pc = {(r['cohort'], r['alias']): float(r['CML_u_rep_mean_s']) for r in c1}
        for coh in ('natural', 'aligned'):
            ranked = [a for a in ('H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B')]
            oa = sorted(ranked, key=lambda a: pa[(coh, a)]); oc = sorted(ranked, key=lambda a: pc.get((coh, a), math.inf))
            rs = {a: pc[(coh, a)] / pa[(coh, a)] for a in ranked + ['H1-AA'] if (coh, a) in pc}
            ratio_c.update({(coh, a): v for a, v in rs.items()})
            cal.append({'protocol_version': 'TSBS-DL-1.0', 'machine_id': 'C', 'deviation_ids': TSBS_DEV, 'benchmark': 'tsbs', 'scale': 'S1 (piloto)',
                        'cohort': coh, 'pair': 'C vs A (mesmo protocolo, piloto S1)', 'kendall_tau_b': tau_b(oc, oa),
                        'cml_ratio_median': med(rs.values()), 'cml_ratio_min': min(rs.values()), 'cml_ratio_max': max(rs.values()),
                        'order_this': ';'.join(oc), 'order_reference': ';'.join(oa)})
    c3m = {(r['cohort'], r['alias']): r for r in (c3 or [])}
    for (coh, a), r in s2.items():
        g = {'protocol_version': 'TSBS-DL-1.0', 'machine_id': 'A' + ('/C' if (coh, a) in c3m else ''), 'deviation_ids': TSBS_DEV_S3 if (coh, a) in c3m else TSBS_DEV,
             'cohort': coh, 'alias': a, 'CML_S1_s': pa.get((coh, a)), 'CML_S2_s': float(r['CML_u_rep_mean_s']), 'TR_S2_pct': r['TR_u'],
             'growth_S2_over_S1': float(r['CML_u_rep_mean_s']) / pa[(coh, a)] if pa.get((coh, a)) else ''}
        if (coh, a) in c3m:
            x = c3m[(coh, a)]; v3 = float(x['CML_u_rep_mean_s'])
            g.update({'CML_S3_s': v3, 'TR_S3_pct': x['TR_u'], 'QCR_S3_pct': x['QCR_u'], 'growth_S3_over_S2_raw': v3 / g['CML_S2_s'],
                      'C_over_A_S1_ratio': ratio_c.get((coh, a), ''),
                      'growth_S3_over_S2_calibrated': (v3 / ratio_c[(coh, a)]) / g['CML_S2_s'] if ratio_c.get((coh, a)) else ''})
        growth.append(g)
    wr('P2_TSBS_GROWTH.csv', growth, ['protocol_version', 'machine_id', 'deviation_ids', 'cohort', 'alias', 'CML_S1_s', 'CML_S2_s', 'TR_S2_pct',
                                      'growth_S2_over_S1', 'CML_S3_s', 'TR_S3_pct', 'QCR_S3_pct', 'growth_S3_over_S2_raw', 'C_over_A_S1_ratio',
                                      'growth_S3_over_S2_calibrated'])
    # storage
    sto = []
    for r in rd(A10 / 'runs/S2/analysis/STORAGE.csv'):
        sto.append({**{k: r[k] for k in ('protocol_version', 'machine_id', 'deviation_ids', 'scale', 'alias', 'live_bytes', 'du_bytes_3_replicas',
                                         'max_partition_bytes', 'writes', 'tables')}})
    if anC is not None and (anC / 'STORAGE.csv').exists():
        for r in rd(anC / 'STORAGE.csv'):
            sto.append({**{k: r[k] for k in ('protocol_version', 'machine_id', 'deviation_ids', 'scale', 'alias', 'live_bytes', 'du_bytes_3_replicas',
                                             'max_partition_bytes', 'writes', 'tables')}, 'deviation_ids': devs(r)})
    wr('P2_TSBS_STORAGE.csv', sto)
    # per-class (full-population classes) S2 vs S3
    cls = []
    for p, m in ((A10 / 'runs/S2/analysis/CLASS_TABLE.csv', 'A'), ((anC / 'CLASS_TABLE.csv') if anC is not None else None, 'C')):
        if p is None or not p.exists():
            continue
        for r in rd(p):
            cls.append({**r, 'deviation_ids': devs(r)})
    if cls:
        wr('P2_TSBS_CLASS_TABLE.csv', cls)
    return rows, sub, floors, cal, growth, sto, c3 is not None, anA, (rj(anC / 'ANALYSIS.json') if anC is not None else None)


# ------------------------------------------------------------------ markdown
def md_table(head, rows):
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows])


def note(k):
    pt, en = NOTE[k]
    return f'\n*Nota:* {pt}  \n*Note:* {en}\n'


DEV_TABLE = """| ID | Mudança | Benchmark | Natureza |
|---|---|---|---|
| D1 | Deadline lógico por consulta (TPCx 10 s; TSBS 60 s pela regra R1), com censura e as métricas QCR, TR, CML e quantis limitados | ambos | protocolo novo |
| D2 | Subconjunto de variantes: TPCx 6, TSBS 8 | ambos | escopo; sem regret global |
| D3 | Rodadas do TSBS: 6 em S2 e 3 em S3 (regra R2 não atingida; limitação declarada) | TSBS | escopo |
| D4 | Compactação e flush da keyspace medida permitidos e registrados | TPCx | regra de admissão |
| D5 | Outbox gravado em lotes (mutações enviadas ao Cassandra idênticas) | TPCx | contabilidade do cliente |
| D6 | Estado semente restaurado de snapshot por variante (hash registrado) | TPCx | preparação |
| D7 | DROP das keyspaces de execuções novas concluídas, depois do hash e da auditoria | TPCx | ambiente |
| D8 | Oráculo em lotes calculado uma vez por consulta e conferência pós-janela de todas as respostas | TSBS | momento da validação |
| D9 | Aquecimento de 1 rodada, sujeito ao deadline | TSBS | preparação |
| D10 | TSBS S3 só na coorte natural (alinhada em S0–S2) | TSBS | escopo |
| D11 | S2 e S3 em máquinas diferentes (A, B, C, D), réplicas com mesmo hardware, imagem (digest) e configuração, com calibração em S0/S1 | ambos | ambiente |
| D12 | Inferência principal no nível da repetição (hierárquica) | ambos | análise |"""


def build():
    T.mkdir(exist_ok=True)
    p1, trans, claims = part1()
    tx, txsub, txfl, txtel, txcal = tpcx()
    tsr, tssub, tsfl, tscal, tsg, tssto, have_c, anA, anC = tsbs()
    wr('P2_SUBSET_RELATIVE.csv', txsub + tssub)
    wr('P2_CALIBRATION_BETWEEN_MACHINES.csv', txcal + tscal, ['protocol_version', 'machine_id', 'deviation_ids', 'benchmark', 'scale', 'cohort', 'pair',
                                                             'kendall_tau_b', 'tie_set_this', 'tie_set_reference', 'cml_ratio_median', 'cml_ratio_min',
                                                             'cml_ratio_max', 'aa_floor_this_pct', 'aa_floor_reference_pct', 'order_this', 'order_reference'])
    L.jdump(S11 / 'manifests/INPUTS.json', {'utc': L.now(), 'machine_C_package_present': have_c, 'inputs_sha256': INPUTS})
    tables = render_tables(p1, trans, tx, txsub, txfl, txtel, txcal, tsr, tssub, tsfl, tscal, tsg, tssto, have_c, anA, anC)
    (S11 / 'TABLES_FOR_ARTICLE.md').write_text(tables)
    (S11 / 'STEP11_REPORT.md').write_text(render_report(p1, trans, tx, txsub, txfl, txtel, txcal, tsr, tssub, tsfl, tscal, tsg, tssto, have_c, anA, anC))
    print('step11 built; machine C present:', have_c)


# ------------------------------------------------------------------ article tables
BN = {'iot': 'IoT', 'tpcx': 'TPCx', 'tsbs_natural': 'TSBS natural', 'tsbs_aligned': 'TSBS alinhada'}
TX_ORDER = ['H1', 'H2', 'h_bdd6', 'baseline', 'H1-AA', 'baseline-AA']
TS_ORDER = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B', 'H1-AA']


def yn(v):
    return 'sim' if b(v) else 'não'


T1_HEAD = ['benchmark', 'escala', '|universo|', '|HBench|', 'DSR', 'regret global', 'Ibest', 'Ibest (A/A)', 'Inear (≤ 5 %)', 'rank 1 no empate',
           'retenção de Pareto', 'piso A/A']
T1_DEFS = ('Definições (Parte 1): **regret global** = menor latência de decisão no HBench / melhor latência do universo − 1; '
           '**Ibest** = o melhor medido (estimativa pontual) pertence ao HBench (Ibest = sim ⇔ regret = 0); '
           '**Ibest (A/A)** = algum membro do HBench está no conjunto de empate com o melhor (teste pareado contra o piso A/A do Step 7); '
           '**Inear** = algum membro do HBench a ≤ 5 % do melhor; **rank 1 no empate** = o rank 1 analítico do HBench está no conjunto de '
           'empate (coluna `top1_within_noise` do Step 7, que não é Ibest). Fonte: `step07_performance/analysis` e a recomputação independente '
           '`step08_final_analysis/statistical_analysis/PRESERVATION_AUDIT.csv` (valores conferidos no build).  \n'
           '*Definitions (Part 1):* **global regret** = best HBench decision latency / best latency in the universe − 1; **Ibest** = the measured '
           'best (point estimate) is in HBench (Ibest = yes ⇔ regret = 0); **Ibest (A/A)** = some HBench member is in the tie set of the best '
           '(paired test against the Step 7 A/A floor); **Inear** = some HBench member within 5 % of the best; **rank 1 tied** = HBench analytical '
           'rank 1 is in the tie set (Step 7 column `top1_within_noise`, which is not Ibest).')


def gmark(g, k):
    """S3/S2 growth: '≥ x' when only S3 is censored (true lower bound); 'x †' when S2 is censored too (no bound guaranteed)."""
    v = g.get(k)
    if v in (None, ''):
        return '—'
    return (fnum(v, 2) + ' †') if float(g['TR_S2_pct']) > 0 else ('≥ ' + fnum(v, 2))


def t1_rows(p1):
    return [[BN[r['benchmark']], r['scale'], r['universe_size'], r['hbench_size'], fnum(r['DSR'], 1, True) + ' %', fnum(r['regret_pct'], 2) + ' %',
             yn(r['Ibest_strict']), yn(r['Ibest_AA_tie']), yn(r['Inear_5pct']), yn(r['rank1_within_noise']), fnum(r['pareto_retention'], 2),
             fnum(r['aa_noise_floor_pct'], 1) + ' %'] for r in sorted(p1, key=lambda r: (list(BN).index(r['benchmark']), r['scale']))]


def tx_cell(tx, m, s, a):
    r = next((r for r in tx if r['machine_id'] == m and r['scale'] == s and r['alias'] == a), None)
    return r


def render_tables(p1, trans, tx, txsub, txfl, txtel, txcal, tsr, tssub, tsfl, tscal, tsg, tssto, have_c, anA, anC):
    o = ['# TABLES FOR ARTICLE — Step 11 (análise unificada, máquina A)', '',
         'Todas as tabelas trazem `protocol_version`, `machine_id` e `deviation_ids` nos CSVs de `tables/`. Desvios D1–D12: Seção 3 de '
         '`prompts_escalas_S2_S3_v5.md` (resumo no fim deste arquivo).', '']
    if not have_c:
        o += ['> **PROVISÓRIO:** o pacote TSBS S3 da máquina C ainda não chegou; as linhas de S3 do TSBS estão marcadas como pendentes.', '']
    o += ['## Parte 1 — Exhaustive design-space evaluation (S0/S1; IoT S0–S3)', '',
          '### Tabela 1. Avaliação exaustiva do espaço de projeto (Step 7, máquina A)', '',
          md_table(T1_HEAD, t1_rows(p1)),
          '', T1_DEFS, '', 'Ressalvas da auditoria 8D: ' + '; '.join(sorted({r['qualification_8D'] for r in p1})) + '.', note('p1'),
          '### Tabela 2. Identidade do melhor medido entre escalas (Step 7)', '',
          md_table(['benchmark', 'transição', 'melhor preservado'], [[BN[r['benchmark']], r['transition'], 'sim' if b(r['best_identity_preserved']) else 'não'] for r in trans]),
          note('p1'), '## Parte 2 — Large-scale selected-schema evaluation (S0–S3 sob deadline)', '',
          '### Tabela 3. TPCx S0–S3 (máquinas B e D; deadline 10 s): CML ms [IC t 95 % por repetição], QCR = 100 % e TR = 0 % em todas as células', '']
    head = ['máquina', 'escala'] + TX_ORDER
    rows = []
    for m, scales in (('B', ('S0', 'S1', 'S2')), ('D', ('S0', 'S1', 'S3'))):
        for s in scales:
            line = [m, s]
            for a in TX_ORDER:
                r = tx_cell(tx, m, s, a)
                line.append(f"{fnum(r['CML_ms'], 2)} [{fnum(r['CML_t95_lo_ms'], 2)}; {fnum(r['CML_t95_hi_ms'], 2)}]" if r else '—')
            rows.append(line)
    o += [md_table(head, rows), '', 'QCR/TR/erros/incorretas: ' + summary_status(tx) + '.', note('tpcx')]
    o += ['### Tabela 4. TPCx em S2 (B) e S3 (D): caudas limitadas, ingestão, armazenamento e partição', '',
          md_table(['máquina', 'escala', 'variante', 'p50 / p95 / p99 ms', 'ingestão ev/s', 'vivos MB/nó', 'maior partição MB', 'compactações/janela'],
                   [[r['machine_id'], r['scale'], r['alias'], f"{fnum(r['p50_capped_ms'], 1)} / {fnum(r['p95_capped_ms'], 1)} / {fnum(r['p99_capped_ms'], 1)}",
                     fnum(r['ingest_ev_s'], 0), fnum(r['storage_live_MB_per_node'], 1), fnum(r['largest_partition_MB'], 1),
                     fnum(next((t['compactions_per_window'] for t in txtel if t['machine_id'] == r['machine_id'] and t['scale'] == r['scale'] and t['alias'] == r['alias']), ''), 1)]
                    for r in tx if (r['machine_id'], r['scale']) in (('B', 'S2'), ('D', 'S3')) and not r['alias'].endswith('-AA')]),
          note('tpcx')]
    o += ['### Tabela 5. TSBS S2 (máquina A, coortes natural e alinhada) e S3 (máquina C, coorte natural; D10); deadline 60 s', '']
    head = ['máquina', 'escala', 'coorte'] + TS_ORDER
    rows = []
    for m, s, coh in (('A', 'S1', 'natural'), ('A', 'S2', 'natural'), ('C', 'S3', 'natural'), ('A', 'S1', 'aligned'), ('A', 'S2', 'aligned')):
        line = [m, s + (' (piloto)' if s == 'S1' else ''), coh]
        for a in TS_ORDER:
            r = next((r for r in tsr if r['machine_id'] == m and r['scale'] == s and r['cohort'] == coh and r['alias'] == a), None)
            if r is None:
                line.append('pendente' if m == 'C' and not have_c else '—'); continue
            q = float(r['QCR_pct'])
            line.append(f"{fnum(r['CML_s'], 3)} s" + (f" · QCR {fnum(q, 1)} %" if q < 100 else ''))
        rows.append(line)
    o += [md_table(head, rows), '', 'Células: CML (média por repetição, s); QCR mostrado quando < 100 %. Erros e incorretas: ' + summary_status_ts(tsr) + '.',
          note('tsbs')]
    o += ['### Tabela 6. Métricas relativas ao subconjunto (ordem R4, conjunto de empate com o melhor e piso A/A); não são regret global (D2)', '',
          md_table(['benchmark', 'máquina', 'escala', 'coorte', 'ordem R4', 'empate (critério principal, D12)', 'empate pelo piso de leituras (descritivo)',
                    'piso A/A'], subset_rows(txsub, txfl, tssub, tsfl, have_c)),
          '', 'O critério de empate é o mesmo em todas as escalas de cada benchmark e foi fixado antes dos resultados: no TPCx, IC 95 % por '
          'repetição da razão contra o baseline; no TSBS, o veredito TIE do analisador congelado (bootstrap pareado sobre as 5 repetições). No TPCx, '
          'o piso por bootstrap de leituras é só descritivo.  \n*The tie criterion is the same at every scale of each benchmark and was fixed before '
          'the results: for TPCx, the repetition-level 95 % CI of the ratio vs baseline; for TSBS, the frozen analyzer TIE verdict (paired bootstrap '
          'over the 5 repetitions). For TPCx, the read-level bootstrap floor is descriptive only.*', note('both')]
    o += ['### Tabela 7. Calibração entre máquinas (R5; mesmo protocolo em S0/S1)', '',
          md_table(['benchmark', 'escala', 'coorte', 'par', 'τ-b', 'razão CML mediana', 'empate (esta / ref.)'], cal_rows(txcal, tscal, have_c)),
          '', 'Paridade de ambiente: B 0 diferenças críticas (7 não críticas); D 0 críticas (3 não críticas); C: ' +
          ('0 críticas (4 não críticas: versão menor do Ubuntu, Docker 29.x, memória total do host com diferença < 0,01 %, Java do host não usado)'
           if have_c else 'pendente') + '.', note('both')]
    o += ['### Tabela 8. Crescimento da CML entre escalas (TSBS, coorte natural; S2→S3 entre máquinas, bruto e calibrado por C/A em S1). '
          'S3/S2 é limite inferior (≥): a CML de S3 é truncada em 60 s', '',
          md_table(['variante', 'S1 (A) s', 'S2 (A) s', 'S2/S1', 'S3 (C) s', 'S3/S2 bruto (limite inferior)', 'S3/S2 calibrado (limite inferior)', 'TR S3 %'],
                   [[g['alias'], fnum(g['CML_S1_s'], 3), fnum(g['CML_S2_s'], 3), fnum(g['growth_S2_over_S1'], 2), fnum(g.get('CML_S3_s'), 3),
                     gmark(g, 'growth_S3_over_S2_raw'), gmark(g, 'growth_S3_over_S2_calibrated'),
                     fnum(g.get('TR_S3_pct'), 1)]
                    for g in sorted((g for g in tsg if g['cohort'] == 'natural'), key=lambda g: TS_ORDER.index(g['alias']))]),
          '', '≥: limite inferior. Em S3, 28,75 % das consultas das variantes H e Raw chegam ao deadline e contam 60 s; como elas não têm timeouts '
          'em S2, a razão S3/S2 subestima o crescimento real. †: B tem consultas censuradas nas duas escalas (12,3 % em S2, 30 % em S3); a razão '
          '1,69× compara duas médias truncadas e não é limite em nenhum sentido, então não deve ser lida como crescimento de B. S2→S3 também mistura '
          'escala e máquina (D11).  \n*≥: lower bound. At S3, 28.75 % of H and Raw queries hit the deadline and count as 60 s; since these variants '
          'have no timeouts at S2, the S3/S2 ratio understates the true growth. †: B is censored at both scales (12.3 % at S2, 30 % at S3); its 1.69× '
          'ratio compares two truncated means and is not a bound in either direction, so it must not be read as B\'s growth. S2→S3 also mixes '
          'scale and machine (D11).*', note('tsbs')]
    o += ['### Tabela 9. Armazenamento TSBS (vivos, 3 réplicas) e maior partição', '',
          md_table(['máquina', 'escala', 'variante', 'bytes vivos (soma dos nós)', 'du 3 réplicas', 'maior partição (bytes)', 'escritas'],
                   [[r['machine_id'], r['scale'], r['alias'], f"{int(r['live_bytes']):,}".replace(',', '.'), f"{int(r['du_bytes_3_replicas']):,}".replace(',', '.'),
                     f"{int(r['max_partition_bytes']):,}".replace(',', '.'), f"{int(r['writes']):,}".replace(',', '.')] for r in tssto]),
          note('tsbs')]
    o += ['## Nota padrão das tabelas / Standard table note', '',
          '- **PT:** "Medido nos protocolos com deadline limitado (TSBS-DL-1.0: D1–D3, D8–D12; TPCX-DL-1.0: D1, D2, D4–D7, D11, D12); '
          'não diretamente comparável com o protocolo exaustivo S0/S1."',
          '- **EN:** "Measured under the bounded-deadline protocol (TSBS-DL-1.0; deviations D1–D3, D8–D12 / TPCX-DL-1.0; deviations D1, D2, '
          'D4–D7, D11, D12); not directly comparable with the exhaustive S0/S1 protocol."', '',
          '## Parágrafo de método (PT)', '', METHOD_PT, '', '## Method paragraph (EN)', '', METHOD_EN, '',
          '## Desvios D1–D12', '', DEV_TABLE, '']
    return '\n'.join(o)


def summary_status(tx):
    q = all(float(r['QCR_pct']) == 100 for r in tx); t = all(float(r['TR_pct']) == 0 for r in tx)
    e = all(float(r['ERR_pct']) == 0 for r in tx); i = all(float(r['IR_pct']) == 0 for r in tx)
    return f"QCR 100 % em todas: {'sim' if q else 'não'}; TR 0 %: {'sim' if t else 'não'}; erros 0: {'sim' if e else 'não'}; incorretas 0: {'sim' if i else 'não'}"


def summary_status_ts(tsr):
    e = max(float(r['ERR_pct']) for r in tsr); i = max(float(r['IR_pct']) for r in tsr)
    return f'erro máximo {fnum(e, 1)} %, incorretas máximo {fnum(i, 1)} %'


def rep_ties():
    """TPCx primary tie criterion (D12): repetition-level 95 % CI of CML ratio vs baseline includes 1 (B: REP_LEVEL_INFERENCE; D: T5)."""
    t = {}
    for r in rd(PB / 'analysis/REP_LEVEL_INFERENCE.csv'):
        c = r['comparison']
        if c.endswith(' vs baseline') and 'A/A' not in c and float(r['ci95_ratio_lo']) <= 1 <= float(r['ci95_ratio_hi']):
            t.setdefault(('B', r['scale']), {'baseline'}).add(c.split()[0].replace('h_bdd', 'h_bdd6'))
        t.setdefault(('B', r['scale']), {'baseline'})
    for r in rd(PD / 'analysis/tables/T5_SUBSET_RELATIVE.csv'):
        a = r['alias'].split()[0]
        t.setdefault(('D', r['scale']), {'baseline'})
        if a != 'baseline' and float(r['ratio_ci95_lo']) <= 1 <= float(r['ratio_ci95_hi']):
            t[('D', r['scale'])].add(a)
    return t


def subset_rows(txsub, txfl, tssub, tsfl, have_c):
    out = []; rt = rep_ties()
    for m, scales in (('B', ('S0', 'S1', 'S2')), ('D', ('S0', 'S1', 'S3'))):
        for s in scales:
            rs = sorted((r for r in txsub if r['machine_id'] == m and r['scale'] == s), key=lambda r: int(r['R4_position']))
            out.append(['TPCx', m, s, '—', ' > '.join(r['alias'] for r in rs),
                        '{' + ', '.join(r['alias'] for r in rs if r['alias'] in rt[(m, s)]) + '}',
                        '{' + ', '.join(r['alias'] for r in rs if b(r['in_tie_set_of_best'])) + '}', fnum(txfl.get((m, s)), 1) + ' %'])
    for m, s, coh in (('A', 'S2', 'natural'), ('A', 'S2', 'aligned'), ('C', 'S3', 'natural')):
        rs = sorted((r for r in tssub if r['machine_id'] == m and r['scale'] == s and r['cohort'] == coh), key=lambda r: int(r['R4_position']))
        if not rs:
            out.append(['TSBS', m, s, coh, 'pendente' if not have_c else '—', '—', '—', '—']); continue
        out.append(['TSBS', m, s, coh, ' > '.join(r['alias'] for r in rs),
                    '{' + ', '.join(r['alias'] for r in rs if b(r['in_tie_set_of_best'])) + '}',
                    '—', fnum(tsfl.get((m, s, coh)), 1) + ' %'])
    return out


def cal_rows(txcal, tscal, have_c):
    out = [['TPCx', r['scale'], '—', r['pair'], fnum(r['kendall_tau_b'], 2), fnum(r['cml_ratio_median'], 3), f"{{{r['tie_set_this']}}} / {{{r['tie_set_reference']}}}"]
           for r in txcal]
    if tscal:
        out += [['TSBS', r['scale'], r['cohort'], r['pair'], fnum(r['kendall_tau_b'], 2),
                 f"{fnum(r['cml_ratio_median'], 3)} ({fnum(r['cml_ratio_min'], 2)}–{fnum(r['cml_ratio_max'], 2)})", '—'] for r in tscal]
    elif not have_c:
        out.append(['TSBS', 'S1 (piloto)', 'natural/alinhada', 'C vs A', 'pendente', 'pendente', '—'])
    return out


METHOD_PT = (
    'A avaliação tem duas partes. A primeira (*exhaustive design-space evaluation*) usa o protocolo original do Step 7 na máquina A: '
    'todas as implantações viáveis de IoT (S0–S3), TPCx e TSBS (S0–S1) foram medidas sem deadline, o que permite regret, Ibest, Inear e '
    'retenção de Pareto globais. A segunda (*large-scale selected-schema evaluation*) mede um subconjunto congelado de variantes (TPCx 6, '
    'TSBS 8, incluindo réplicas A/A; D2) em S0–S3 sob um deadline lógico por consulta que cobre o plano de consulta inteiro (TPCx 10 s, '
    'TSBS 60 s pela regra pré-declarada R1; D1). Uma consulta que não termina no deadline é um timeout censurado em T: entra na CML '
    '(média de min(t, T)) e nos quantis limitados, nunca é imputada, e nenhuma nova requisição é enviada depois do deadline; o trabalho '
    'residual é drenado fora da latência. As métricas são QCR, TR, taxa de erros, taxa de incorretas e CML, com pesos uniformes por classe. '
    'No TSBS, o oráculo é calculado uma vez, em lotes, e toda resposta concluída é conferida depois da janela (D8); há uma rodada de '
    'aquecimento sob o deadline (D9) e 6 rodadas em S2 e 3 em S3 (D3), com S3 só na coorte natural (D10). No TPCx, compactação e flush '
    'da keyspace medida são permitidos e registrados (D4), o outbox é gravado em lotes (D5), o estado semente é restaurado de um snapshot '
    'com hash conferido (D6) e as keyspaces concluídas são removidas depois da auditoria (D7). As campanhas rodaram em quatro máquinas '
    'réplicas (D11): A (TSBS S2), B (TPCx S0–S2), C (TSBS S3) e D (TPCx S0, S1, S3), com o mesmo modelo de CPU, imagem do Cassandra 4.1.12 '
    'fixada por digest, cpusets, limites de memória e swap 0; a paridade foi verificada antes das medições e a comparabilidade foi calibrada '
    'repetindo S0/S1 (TPCx) ou o piloto S1 (TSBS) em cada máquina (R5). A inferência principal é no nível da repetição (5 repetições com '
    'reinício a frio; intervalo t, bootstrap pareado sobre repetições e piso A/A; D12). A ordem R4 (QCR, depois CML) é uma regra nova sob '
    'orçamento e não substitui o ranking original; no subconjunto só se reportam métricas relativas ao subconjunto.')
METHOD_EN = (
    'The evaluation has two parts. The *exhaustive design-space evaluation* uses the original Step 7 protocol on machine A: every feasible '
    'deployment of IoT (S0–S3), TPCx and TSBS (S0–S1) was measured without a deadline, which supports global regret, Ibest, Inear and '
    'Pareto retention. The *large-scale selected-schema evaluation* measures a frozen subset of variants (6 for TPCx, 8 for TSBS, including '
    'A/A replicas; D2) at S0–S3 under a per-query logical deadline covering the whole query plan (10 s for TPCx; 60 s for TSBS by the '
    'pre-declared rule R1; D1). A query that does not finish by the deadline is a timeout censored at T: it enters the censored mean latency '
    '(CML, mean of min(t, T)) and the capped quantiles, is never imputed, and no new request is issued after the deadline; residual work is '
    'drained off the clock. Metrics are QCR, TR, error rate, incorrect-answer rate and CML with uniform class weights. For TSBS, the oracle '
    'is computed once in batches and every completed answer is checked after the window (D8); one warm-up round runs under the deadline '
    '(D9), with 6 timed rounds at S2 and 3 at S3 (D3), and S3 covers the natural cohort only (D10). For TPCx, compaction and flush of the '
    'measured keyspace are allowed and logged (D4), the outbox is written in batches (D5), the seed state is restored from a hash-checked '
    'snapshot (D6) and finished keyspaces are dropped after auditing (D7). Campaigns ran on four replica machines (D11): A (TSBS S2), '
    'B (TPCx S0–S2), C (TSBS S3) and D (TPCx S0, S1, S3), with the same CPU model, digest-pinned Cassandra 4.1.12 image, cpusets, memory '
    'limits and no swap; parity was verified before measuring and comparability was calibrated by repeating S0/S1 (TPCx) or the S1 pilot '
    '(TSBS) on each machine (R5). Primary inference is at the repetition level (5 cold-restart repetitions; t interval, paired bootstrap '
    'over repetitions and A/A floor; D12). The R4 order (QCR, then CML) is a new rule under budget and does not replace the original '
    'ranking; only subset-relative metrics are reported for the subset.')


# ------------------------------------------------------------------ report
def render_report(p1, trans, tx, txsub, txfl, txtel, txcal, tsr, tssub, tsfl, tscal, tsg, tssto, have_c, anA, anC):
    def cml(m, s, a):
        r = tx_cell(tx, m, s, a); return float(r['CML_ms']) if r else float('nan')
    tsA = {(r['scale'], r['cohort'], r['alias']): r for r in tsr if r['machine_id'] == 'A'}
    tsC = {(r['scale'], r['cohort'], r['alias']): r for r in tsr if r['machine_id'] == 'C'}
    bnat = tsA[('S2', 'natural', 'B')]; bali = tsA[('S2', 'aligned', 'B')]
    rl = {}
    for r in rd(PB / 'analysis/REP_LEVEL_INFERENCE.csv'):
        if r['scale'] == 'S2' and r['comparison'] in ('H2 vs baseline', 'h_bdd vs baseline'):
            rl['S2', r['comparison'].split()[0]] = f"{r['comparison'].split()[0]}/baseline = {fnum(r['mean_ratio'],3)} [{fnum(r['ci95_ratio_lo'],3)}; {fnum(r['ci95_ratio_hi'],3)}]"
    for r in rd(PD / 'analysis/tables/T5_SUBSET_RELATIVE.csv'):
        if r['scale'] == 'S3' and r['variant'] in ('h_3f1449e05468', 'h_bdd6bbdce69f'):
            a = TPCX_ALIAS[r['variant']]
            rl['S3', a] = f"{a}/baseline = {fnum(r['CML_ratio_vs_baseline_rep_geomean'],3)} [{fnum(r['ratio_ci95_lo'],3)}; {fnum(r['ratio_ci95_hi'],3)}]"
    o = ['# STEP 11 — Análise unificada (S0–S3, quatro máquinas)', '',
         '> Máquina A, offline. Lê os resultados do Step 7/8D e das campanhas Step 10 de A, B, C e D; escreve só em '
         '`step11_unified_analysis/`. Nada foi commitado nem enviado ao GitHub. Hashes antes/depois: `manifests/HASHES_BEFORE.json`, '
         '`manifests/HASHES_AFTER.json`; entradas com SHA-256: `manifests/INPUTS.json`.', '']
    if not have_c:
        o += ['> **PROVISÓRIO — pacote TSBS S3 da máquina C ainda não recebido.** As conclusões sobre TSBS S3 estão pendentes.', '']
    o += ['## Protocolo e desvios em relação ao Step 7', '', DEV_TABLE, '',
          'Parte 1 usa o protocolo do Step 7 sem desvios. Parte 2: TSBS-DL-1.0 (D1–D3, D8, D9, D11, D12; D10 em S3) e TPCX-DL-1.0 '
          '(D1, D2, D4–D7, D11, D12). Justificativas: `PROTOCOL_DEVIATIONS.md` em cada pasta `step10_*`.', '',
          '## 1. Escopo e fontes', '',
          md_table(['parte', 'benchmark / escalas', 'máquina', 'protocolo', 'fonte'],
                   [['1', 'IoT S0–S3; TPCx S0–S1; TSBS S0–S1', 'A', 'Step 7 (exaustivo)', '`step07_performance/analysis`, ressalvas `step08d_scientific_audit`'],
                    ['2', 'TPCx S0, S1, S2', 'B', 'TPCX-DL-1.0', '`step10_tpcx_S2_hostB`'],
                    ['2', 'TPCx S0, S1, S3', 'D', 'TPCX-DL-1.0', '`step10_tpcx_S3_hostD`'],
                    ['2', 'TSBS S1 (piloto), S2 natural + alinhada', 'A', 'TSBS-DL-1.0', '`step10_tsbs_deadline`'],
                    ['2', 'TSBS S1 (calibração), S3 natural', 'C', 'TSBS-DL-1.0', '`step10_tsbs_S3_hostC`' + ('' if have_c else ' (pendente)')]]),
          '', '## 2. Parte 1 — Exhaustive design-space evaluation', '',
          md_table(T1_HEAD, t1_rows(p1)), '', T1_DEFS, '',
          '- **Regret global:** 0 em IoT (todas as escalas), TPCx S0 e TSBS alinhada; 1,3 % em TPCx S1 e 1,2–1,4 % em TSBS natural, sempre abaixo do '
          'piso A/A da célula; Inear = sim em todas as células.',
          '- **Ibest:** o melhor medido está no HBench em IoT (S0–S3), TPCx S0 e TSBS alinhada (S0, S1), onde o regret é 0; não está em TPCx S1 '
          'nem em TSBS natural (S0, S1). Nesses três casos, um membro do HBench está no conjunto de empate com o melhor (Ibest (A/A) = sim) e a ≤ 5 %; '
          'o regret (1,2–1,4 %) fica abaixo do piso A/A de cada célula (2,6–5,5 %).',
          '- **Rank 1 analítico:** fica no conjunto de empate com o melhor em IoT e no TSBS (as duas coortes), mas não no TPCx (S0 e S1). No TPCx S0, '
          'o melhor está no HBench (regret 0), mas não é o rank 1. Por isso a coluna "rank 1 no empate" (`top1_within_noise` do Step 7) não deve ser '
          'lida como Ibest.',
          '- **Pareto:** retenção 0 em TSBS natural (8D: não é ruído, vem do armazenamento, +8,1 %); 0,4–0,6 em TPCx e TSBS alinhada; 1,0 em IoT S1–S3.',
          '- **Ressalvas 8D mantidas:** o HBench IoT não é mais rápido que a referência otimizada para Q8; seguir só o rank analítico 1 no TPCx '
          'não dá desempenho próximo do melhor (regret 71,4 % / 377,1 %); a estabilidade entre escalas (DStR = 1) vale com ressalvas.', '',
          '## 3. Parte 2 — Large-scale selected-schema evaluation', '', '### 3.1 TPCx S0–S3 (B e D; deadline 10 s)', '',
          f"- **Integridade:** {summary_status(tx)}. Nenhuma leitura chegou ao deadline; nenhum quantil censurado.",
          f"- **H1 (uma requisição por série) se afasta com a escala:** CML/baseline = {fnum(cml('B','S0','H1')/cml('B','S0','baseline'))}× (S0, B), "
          f"{fnum(cml('B','S1','H1')/cml('B','S1','baseline'))}× (S1, B), {fnum(cml('B','S2','H1')/cml('B','S2','baseline'))}× (S2, B), "
          f"{fnum(cml('D','S3','H1')/cml('D','S3','baseline'))}× (S3, D).",
          '- **Critério de empate do TPCx (o mesmo em todas as escalas):** IC 95 % por repetição da razão de CML contra o baseline (D12); há empate '
          'quando o IC inclui 1. O piso A/A por bootstrap de leituras (Tabela 6) é só descritivo.',
          f"- **H2, h_bdd6 e baseline:** juntos em todas as escalas (dentro de 6 %); empatados em S0 e S1 nas duas máquinas e em S2 (B) (ICs incluem 1); "
          "só em S3 (D) o empate se desfaz.",
          f"  - S2 (B): {rl['S2','h_bdd']} e {rl['S2','H2']} (ICs incluem 1). O piso de leituras ({fnum(txfl.get(('B','S2')),1)} %) deixaria só o "
          "baseline, mas não é o critério; B registra que esse piso subestima a variação entre execuções.",
          f"  - S3 (D): pelo mesmo critério, o empate se desfaz: baseline {fnum(cml('D','S3','baseline'),1)} ms < H2 {fnum(cml('D','S3','H2'),1)} ms < "
          f"h_bdd6 {fnum(cml('D','S3','h_bdd6'),1)} ms; {rl['S3','H2']} e {rl['S3','h_bdd6']} (ICs acima de 1). O piso de leituras ({fnum(txfl.get(('D','S3')),2)} %) concorda, mas não é o critério.",
          '- **Custo das variantes TS3 está na escrita:** H2 e h_bdd6 fazem escrita dupla, ingerem cerca de metade (≈1 270–1 330 contra ≈2 390–2 600 ev/s) '
          'e usam cerca do dobro de CPU. Em S2 (B) só elas compactaram na janela (6 por janela); em S3 (D) todas as janelas tiveram compactação '
          '(18 por janela nelas contra 6 nas de tabela única) (D4).',
          '- **Tamanho de partição:** não encontramos degradação associada ao tamanho de partição dentro de S3 (D): com partições TS3 de até '
          '~322 MB, ρ de Spearman 0,03–0,08 entre latência e tamanho, mas esse tamanho é estimado por leitura (crescimento linear até o tamanho '
          'final), não medido. Entre escalas (B), a CML cresce com a maior partição (inclinação log-log 0,47–0,57 em S0–S2, só 3 pontos); esse '
          'efeito não se separa do crescimento do volume de dados.', '',
          '### 3.2 TSBS S2 (A) e S3 (C); deadline 60 s', '',
          f"- **S2 (A), 5/5 repetições válidas, 0 incorretas:** H1–H5, Raw e H1-AA com QCR 100 % nas duas coortes. A referência B tem "
          f"QCR {fnum(bnat['QCR_pct'],1)} % (natural) e {fnum(bali['QCR_pct'],1)} % (alinhada); seus timeouts estão em Q15 (100 %), Q14 e Q12.",
          f"- **Coorte natural S2:** H1–H5 e Raw empatados (CML 8,14–8,24 s; piso A/A {fnum(tsfl[('A','S2','natural')],1)} %); B {fnum(bnat['CML_s'],2)} s.",
          f"- **Coorte alinhada S2:** H1–H5 3,85–4,19 s contra Raw {fnum(tsA[('S2','aligned','Raw')]['CML_s'],2)} s e B {fnum(bali['CML_s'],2)} s; "
          "nas classes de população inteira AQ10–AQ12 e AQ16 as variantes H são 5–40× mais rápidas que Raw.",
          '- **Crescimento S1→S2 (mesma máquina e protocolo):** ~9,6× na CML natural das variantes H/Raw, coerente com o crescimento da população consultada (×10 hosts).']
    if have_c:
        nat = [g for g in tsg if g['cohort'] == 'natural' and g.get('CML_S3_s') is not None]
        ordC = anC['r4_order']['natural']; tieC = anC['subset_relative']['natural']['tie_set_with_best']
        o += [f"- **S3 (C), coorte natural (D10):** ordem R4 (melhor → pior) {' > '.join(ordC)}; empate com o melhor {{{', '.join(tieC)}}}; piso A/A "
              f"{fnum(tsfl.get(('C','S3','natural')),1)} %; 5/5 repetições válidas (mais 1 janela descartada pelo guard de isolamento e repetida); 0 incorretas.",
              '- **Em S3 o deadline domina:** as classes de população inteira NQ11, NQ12, NQ14 e NQ15 ficam 100 % censuradas em todas as variantes e NQ16 '
              '60 %; NQ10 só tem timeouts em B (20 %). Por isso QCR é 71,25 % em H1–H5, Raw e H1-AA e 70,0 % em B, e a CML (21,0–21,5 s) é dominada '
              'pelas consultas censuradas (60 s cada); p95 e p99 agregados caem no deadline (censurados, limites inferiores). As variantes H e Raw '
              'diferem menos que o piso A/A; B só se separa pela QCR (NQ10).',
              '- **QCR/TR em S3:** ' + '; '.join(f"{g['alias']} QCR {fnum(g['QCR_S3_pct'],1)} % / TR {fnum(g['TR_S3_pct'],1)} %" for g in
                                               sorted(nat, key=lambda g: TS_ORDER.index(g['alias']))) + '.',
              '- **Crescimento S2→S3 (entre máquinas, D11; ≥ = limite inferior, † = censurado nas duas escalas, sem limite):** bruto ' + ', '.join(f"{g['alias']} {(gmark(g,'growth_S3_over_S2_raw') + '×').replace(' †×', '× †')}" for g in
                                                                       sorted(nat, key=lambda g: TS_ORDER.index(g['alias']))) +
              ' (a CML de S3 é truncada em 60 s nas classes censuradas; nas variantes H e Raw, sem timeouts em S2, a razão é limite inferior; em B, '
              'censurado nas duas escalas, a razão não é limite e não mede crescimento)'
              '; calibrado pela razão C/A do piloto S1: ' + ', '.join(f"{g['alias']} {(gmark(g,'growth_S3_over_S2_calibrated') + '×').replace(' †×', '× †')}" for g in
                                                                     sorted(nat, key=lambda g: TS_ORDER.index(g['alias'])) if g['growth_S3_over_S2_calibrated'] != '') + '.']
    else:
        o += ['- **S3 (C):** pendente.']
    o += ['', '### 3.3 Calibração entre máquinas (R5)', '',
          md_table(['benchmark', 'escala', 'coorte', 'par', 'τ-b', 'razão CML mediana', 'empate (esta / ref.)'], cal_rows(txcal, tscal, have_c)), '',
          '- **TPCx:** B e D reproduzem o conjunto de empate {baseline, H2, h_bdd6} em S0 e S1; as ordens estritas dentro do empate variam (τ baixo) porque '
          'os pisos A/A em S0/S1 são largos (12–31 %). Nenhuma inversão além dos pisos (R5 = DESCRIPTIVE_CONTINUE).',
          '- **Paridade:** B, C e D com 0 diferenças críticas (digest, versão, CPU, cpusets, memória, swap); diferenças não críticas registradas (versão do '
          'Docker; em C também versão menor do Ubuntu e Java do host, que não é usado).',
          ('- **TSBS C vs A (piloto S1, mesmo protocolo):** razão de CML perto de 1 (mediana 0,97, faixa 0,92–1,06, 8 variantes); τ-b sobre as 7 variantes '
           'sem H1-AA: alta na coorte alinhada e baixa na natural, onde H1–H5 e Raw ficam dentro do piso A/A (A ≈3,5 %, C ≈8 % no piloto), ou seja, '
           'a ordem natural é um empate nas duas máquinas e não uma inversão; B é o pior nas duas máquinas e coortes; o critério R1 dá o mesmo resultado em A e C.')
          if have_c else '- **TSBS C vs A:** pendente.', '',
          '## 4. Ameaças à validade', '',
          '- **Máquinas diferentes (D11):** S2 e S3 vêm de máquinas réplicas distintas. A paridade crítica foi verificada; no TPCx, D e B (mesmo '
          'protocolo) diferem pouco (razão mediana de CML 1,02–1,05), enquanto B e D contra A ficam em 0,77–0,86, comparação que mistura máquina e '
          'protocolo (Step 7 sem deadline e com outbox congelado). Efeitos residuais de máquina não são eliminados. O crescimento S2→S3 do TSBS mistura '
          'escala e máquina; por isso é apresentado bruto e calibrado pela razão C/A do piloto S1.',
          '- **Protocolo novo (D1–D12):** os números da Parte 2 não são comparáveis diretamente com os da Parte 1; o deadline censura a cauda (no TSBS S2 os timeouts se '
          'concentram na referência B; em S3, em cinco classes de população inteira de todas as variantes), e a ordem R4 é uma regra nova, não o ranking original.',
          '- **Subconjunto (D2):** a Parte 2 não permite regret global, Ibest/Inear globais nem Pareto global; uma variante fora do subconjunto pode ser '
          'melhor em S2/S3.',
          '- **Rodadas reduzidas (D3):** a regra R2 (estabilidade com menos rodadas) não foi atingida em A2; S2 com 6 e S3 com 3 rodadas por repetição; a '
          'inferência por repetição (n = 5) tem IC largo quando o ruído entre repetições é alto.',
          '- **TPCx (D4–D7):** compactação durante a janela faz parte do custo das variantes de escrita dupla e não pode ser separada do efeito do projeto; '
          'a ingestão em ev/s mede a contabilidade do cliente com outbox em lotes e não é comparável com o Step 7.',
          '- **Tamanho de partição:** em D, o tamanho por leitura é estimado (linear no workload), não medido por leitura.',
          '- **Coorte alinhada em S3 (D10):** não medida; conclusões de S3 valem só para a coorte natural.',
          '- **Censura em S3:** com deadline de 60 s, cinco classes de população inteira ficam total ou parcialmente censuradas em todas as variantes; '
          'a CML de S3 é limite inferior, o crescimento S2→S3 é limite inferior nas variantes H e Raw e não é limite em B (censurado também em S2), e esses números não distinguem as variantes nessas classes. O deadline foi fixado antes '
          '(regra R1) e não foi alterado depois dos resultados (R6).',
          '- **Integridade:** todas as respostas concluídas foram conferidas (oráculo D8 no TSBS; auditoria de todas as tabelas físicas no TPCx); '
          '0 incorretas. Nenhum artefato anterior foi alterado (guarda de hashes).', '',
          '## 5. Arquivos', '',
          '- `TABLES_FOR_ARTICLE.md` — tabelas do artigo com nota PT/EN, parágrafo de método e tabela D1–D12.',
          '- `tables/*.csv` — P1_EXHAUSTIVE_DESIGN_SPACE, P1_BEST_IDENTITY_ACROSS_SCALES, P2_TPCX_METRICS, P2_TPCX_MAINTENANCE, P2_TSBS_METRICS, '
          'P2_TSBS_GROWTH, P2_TSBS_STORAGE, P2_TSBS_CLASS_TABLE, P2_SUBSET_RELATIVE, P2_CALIBRATION_BETWEEN_MACHINES (todas com protocol_version, '
          'machine_id e deviation_ids).',
          '- `code/build11.py`, `code/integrity11.py`; `manifests/`.', '']
    return '\n'.join(o)


if __name__ == '__main__':
    build()
