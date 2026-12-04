"""Step 07 - analysis of the Step 06 blocks (retrospective; the measured set and the selection were frozen before any measurement).

    ../.venv/bin/python step07_analysis/analysis07.py
Statistics follow the preregistration and reuse the repository's protocol functions (methodology/protocolo_v1/slstats.py:
ci, paired_ratio, noise_floor, verdict) unchanged. The mix metric is the preregistered decision metric
M(d, W) = sum_op f_m(op) x mean latency(op), so the bootstrap is the slstats design (strata = operation x repetition, one shared index
matrix per stratum -> paired) with the f_m weights instead of the uniform class mean.
Instance matching: Q1 and U2 were run with REDUCED_ROUNDS on some deployments (3 rotating instances per repetition, Step 06). For every
deployment those two operations are therefore estimated on the same 3 instances per repetition (full-plan deployments: the mean of
their 3 measured passes per instance), so every comparison is paired on identical inputs.
Outputs: step07_analysis/out/*.csv|json (consumed by Step 08).
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
S6 = MT / 'step06_measurement'
OUT = HERE / 'out'
sys.path.insert(0, str(REPO / 'methodology/protocolo_v1'))
import slstats as S  # noqa: E402

B = 2000
SEED = 20261130
OPS = ['Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2']
MIXES = {w: v['f_m_normalised'] for w, v in json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes'].items()}
MS = json.loads((MT / 'step05_mozaffari_space/MEASURED_SET.json').read_text())
SP = json.loads((MT / 'step05_mozaffari_space/MZF_SPACE.json').read_text())
H1 = {w: MS['h1'][f'SL_mix_{w}'] for w in MIXES}
# weights: the preregistered metric M and the review sensitivity M without Q1 (same f_m, Q1 weight set to 0; ratios are scale-free)
WEIGHTS = {**MIXES, **{f'{w}~semQ1': {op: (0.0 if op == 'Q1' else f) for op, f in MIXES[w].items()} for w in MIXES if MIXES[w]['Q1'] > 0}}
ABE = {'A_MAIS_RAPIDO': 'A_FASTER', 'B_MAIS_RAPIDO': 'B_FASTER', 'EMPATE': 'TIE'}
UNICA = MS['h1']['SL_unica']
MZF = {w: f"MZF_{SP['MZF'][w]}" for w in MIXES}
C6R = ['MZFSL_40c81f7198', 'MZFSL_0042ba907d', 'MZFSL_9da8d09b4b']
POOLS = json.loads((MT / 'step02_workload_oracle/INSTANCE_POOLS.json').read_text())['pools']['SF1']
TCRIT4 = 2.776


def jdump(p, o):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(o, indent=1, sort_keys=True, default=float) + '\n')


def wcsv(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def short(d):
    return d.replace('MZFSL_', 'SL_')[:16]


# ------------------------------------------------------------------ SL-protocol blocks -> cube[dep][op][rep] (ms, instance-aligned)
def load_sl(block):
    run = json.loads((S6 / block / 'RUN.json').read_text())
    reps = run['status']['reps']
    raws = {int(r): S6 / v['raw'] for r, v in reps.items() if v.get('valid')}
    obs = defaultdict(list); rows_n = defaultdict(list); stmts = defaultdict(list); bad = 0; censored = []
    for rep, p in raws.items():
        with gzip.open(p, 'rt') as f:
            for line in f:
                r = json.loads(line)
                if r.get('phase') != 'measured':
                    continue
                if r.get('censored'):
                    censored.append((r['deployment'], r['op'], rep)); continue
                if r.get('error') or r.get('ok') is False:
                    bad += 1; continue
                obs[(r['deployment'], r['op'], rep)].append((r['pass'], r['i'], r['ns'] / 1e6))
                if r.get('rows') is not None:
                    rows_n[(r['deployment'], r['op'])].append(r['rows'])
                if r.get('n_statements') is not None:
                    stmts[(r['deployment'], r['op'])].append(r['n_statements'])
    cube = defaultdict(lambda: defaultdict(dict))
    for (d, op, rep), xs in obs.items():
        if op in ('Q1', 'U2'):
            inst = [(3 * rep + j) % len(POOLS[op]) for j in range(3)]
            by = defaultdict(list)
            for _, i, ms in xs:
                by[i].append(ms)
            if not all(i in by for i in inst):
                continue
            cube[d][op][rep] = np.array([np.mean(by[i]) for i in inst])
        else:
            xs.sort(); cube[d][op][rep] = np.array([ms for _, _, ms in xs])
    return {'cube': cube, 'reps': sorted(raws), 'bad': bad, 'censored': censored,
            'rows': {k: float(np.mean(v)) for k, v in rows_n.items()}, 'stmts': {k: float(np.mean(v)) for k, v in stmts.items()}}


def supports(cube, d, w):
    return all(op in cube[d] for op, f in WEIGHTS[w].items() if f > 0)


def M_point(cube, d, w):
    return float(sum(f * np.concatenate([cube[d][op][r] for r in sorted(cube[d][op])]).mean() for op, f in WEIGHTS[w].items() if f > 0))


def M_rep(cube, d, w, rep):
    return float(sum(f * cube[d][op][rep].mean() for op, f in WEIGHTS[w].items() if f > 0))


def boot_weighted(cube, deps, w, seed=SEED):
    """slstats.bootstrap_mix design with f_m weights: strata (op, rep), one shared index matrix per stratum (paired)."""
    rng = np.random.default_rng(seed); ops = [op for op, f in WEIGHTS[w].items() if f > 0]
    out = {d: np.zeros(B) for d in deps}
    for op in ops:
        reps = sorted(cube[deps[0]][op])
        per = {d: [] for d in deps}
        for rep in reps:
            n = cube[deps[0]][op][rep].size
            for d in deps:
                if cube[d][op].get(rep) is None or cube[d][op][rep].size != n:
                    raise ValueError(f'unpaired {d} {op} {rep}')
            idx = rng.integers(0, n, size=(B, n))
            for d in deps:
                per[d].append(cube[d][op][rep][idx])
        for d in deps:
            out[d] += WEIGHTS[w][op] * np.concatenate(per[d], axis=1).mean(axis=1)
    return {'point': {d: M_point(cube, d, w) for d in deps}, 'samples': out}


def t_logratio(cube, a, b, w, reps):
    lr = np.array([math.log(M_rep(cube, a, w, r) / M_rep(cube, b, w, r)) for r in reps])
    m = lr.mean(); h = TCRIT4 * lr.std(ddof=1) / math.sqrt(lr.size)
    return {'rho_t': math.exp(m), 't_lo': math.exp(m - h), 't_hi': math.exp(m + h), 'favourable_reps': int((lr < 0).sum()), 'n_reps': int(lr.size)}


def aa_floor(cube, w):
    pairs = [(f'{d}_AA', d) for d in list(set(H1.values())) + list(set(MZF.values()))
             if f'{d}_AA' in cube and d in cube and supports(cube, d, w) and supports(cube, f'{d}_AA', w)]
    if not pairs:
        return None, []
    bt = boot_weighted(cube, sorted({x for p in pairs for x in p}), w)
    fl = S.noise_floor(bt, pairs)
    return fl, pairs


# ------------------------------------------------------------------ analyses on an SL-protocol block
def analyse_sl(block, data):
    cube, reps = data['cube'], data['reps']
    deps = sorted(cube)
    rows_metric, rows_h1, rows_regret, rows_aa = [], [], [], []
    for w in WEIGHTS:
        base = w.split('~')[0]; metric = 'M_sem_Q1' if '~' in w else 'M'
        sup = [d for d in deps if supports(cube, d, w)]
        fl, pairs = aa_floor(cube, w)
        floor_ln = fl['noise_floor_abs_ln'] if fl else 0.0
        rows_aa.append({'block': block, 'mix': base, 'metric': metric, 'aa_pairs': ';'.join(f'{a}|{b}' for a, b in pairs), 'noise_floor_pct': fl['noise_floor_pct'] if fl else None})
        bt = boot_weighted(cube, sup, w)
        for d in sup:
            lo, hi = S.ci(bt['samples'][d]); per = [M_rep(cube, d, w, r) for r in reps]
            rows_metric.append({'block': block, 'mix': base, 'metric': metric, 'deployment': d, 'M_ms': bt['point'][d], 'boot_lo': lo, 'boot_hi': hi,
                                'per_rep_ms': ';'.join(f'{x:.3f}' for x in per), 'cv_reps_pct': float(np.std(per, ddof=1) / np.mean(per) * 100)})
        for d in deps:
            if d not in sup:
                rows_metric.append({'block': block, 'mix': base, 'metric': metric, 'deployment': d, 'M_ms': None,
                                    'status': 'NOT_MAINTAINABLE' if d == H1['W1'] else 'NOT_SUPPORTED (no read route / op not in deployment)'})
        # H1: h1(Wi) and SL-unica vs MZF(Wi), REF, DEN
        for a_lab, a in (('h1', H1[base]), ('SL_unica', UNICA)):
            for b_lab, b in (('MZF', MZF[base]), ('REF', 'MZF_RRRR'), ('DEN', 'MZF_DDDD')):
                if a not in sup or b not in sup:
                    rows_h1.append({'block': block, 'mix': base, 'metric': metric, 'a_role': a_lab, 'a': a, 'b_role': b_lab, 'b': b, 'verdict_H1': 'NOT_EVALUABLE',
                                    'reason': 'NOT_MAINTAINABLE' if a == H1['W1'] and base != 'W1' else 'deployment lacks an operation of the mix'})
                    continue
                pr = S.paired_ratio(bt, a, b); t = t_logratio(cube, a, b, w, reps)
                v = S.verdict(pr, floor_ln)
                comp = 'COMPETITIVE' if (pr['ratio'] <= 1.05 or v == 'EMPATE') else 'NOT_COMPETITIVE'
                note = ''
                if v == 'EMPATE' and fl and fl['noise_floor_pct'] >= 50:
                    note = f"indistinguível no nível de ruído (piso A/A {fl['noise_floor_pct']:.0f} %)"
                rows_h1.append({'block': block, 'mix': base, 'metric': metric, 'a_role': a_lab, 'a': a, 'b_role': b_lab, 'b': b, 'ratio': pr['ratio'],
                                'boot_lo': pr['ci_lo'], 'boot_hi': pr['ci_hi'], **t, 'aa_floor_pct': fl['noise_floor_pct'] if fl else None,
                                'verdict_ABE': ABE[v], 'verdict_H1': comp, 'note': note})
        # regret within H u Omega_MZF(16) u C6-R (C6-R only where measured in the same block); preregistered metric only
        if metric != 'M':
            continue
        space = [d for d in sup if not d.endswith('_AA')]
        best = min(space, key=lambda d: bt['point'][d])
        for d in space:
            pr = S.paired_ratio(bt, d, best) if d != best else {'ratio': 1.0, 'ci_lo': 1.0, 'ci_hi': 1.0, 'ln_ratio': 0.0}
            rows_regret.append({'block': block, 'mix': w, 'deployment': d, 'M_ms': bt['point'][d], 'best': best, 'regret': pr['ratio'] - 1,
                                'tied_with_best': d == best or S.verdict(pr, floor_ln) == 'EMPATE', 'near_5pct': pr['ratio'] <= 1.05,
                                'rank': sorted(space, key=lambda x: bt['point'][x]).index(d) + 1, 'space_size': len(space),
                                'role': ';'.join(r for r, x in (('h1', H1[base]), ('SL_unica', UNICA), ('MZF', MZF[base]), ('REF', 'MZF_RRRR'), ('DEN', 'MZF_DDDD')) if x == d)})
    return rows_metric, rows_h1, rows_regret, rows_aa


def per_op(block, data):
    cube = data['cube']; rows = []
    for d in sorted(cube):
        for op in OPS:
            if op not in cube[d]:
                continue
            x = np.concatenate([cube[d][op][r] for r in sorted(cube[d][op])]); dsc = S.describe(x)
            rows.append({'block': block, 'deployment': d, 'op': op, **dsc, 'rows_mean': data['rows'].get((d, op)), 'n_statements_mean': data['stmts'].get((d, op)),
                         'instances': 'matched 3/rep' if op in ('Q1', 'U2') else 'full pool'})
    return rows


# ------------------------------------------------------------------ storage (form b = deployment's own tables, live bytes summed over nodes)
def storage(block):
    st = json.loads((S6 / block / 'STORAGE.json').read_text())
    sys.path.insert(0, str(S6)); import data06 as DA; import deploy06 as DP  # noqa
    sl = DA.sl_deployments(); out = []
    ks = {'sl': 'mzf_sl_rf1' if block.startswith('R') else 'mzf_sl', 'mz': 'mzf_mz_rf1' if block.startswith('R') else 'mzf_mz'}
    for c in SP['configurations']:
        R = lambda q: SP['configurations'][c]['decisions'][q] == 'Ref'
        tabs = [f"emp_w{int(R('Q4'))}m{int(R('Q3'))}", f"dept_w{int(R('Q1'))}m{int(R('Q2'))}"] + \
               [t for q, t in (('Q1', 'employees_works_departments'), ('Q2', 'employees_manages_departments'), ('Q3', 'departments_manages_employees'), ('Q4', 'departments_works_employees')) if not R(q)]
        ts = st[ks['mz']]['tablestats']
        out.append({'block': block, 'deployment': f'MZF_{c}', 'tables': ';'.join(tabs), 'live_bytes_all_replicas': sum(ts[t]['space_used_live_bytes_sum_nodes'] for t in tabs if t in ts),
                    'MB_per_replica_set': sum(ts[t]['space_used_live_bytes_sum_nodes'] for t in tabs if t in ts) / 1e6})
    for d, dep in sl.items():
        tabs = sorted({s['name'] for s in dep['tables'].values()}); ts = st[ks['sl']]['tablestats']
        if not all(t in ts for t in tabs):
            continue
        out.append({'block': block, 'deployment': d, 'tables': ';'.join(tabs), 'live_bytes_all_replicas': sum(ts[t]['space_used_live_bytes_sum_nodes'] for t in tabs),
                    'MB_per_replica_set': sum(ts[t]['space_used_live_bytes_sum_nodes'] for t in tabs) / 1e6,
                    'MB_without_C0_archive': sum(ts[s['name']]['space_used_live_bytes_sum_nodes'] for s in dep['tables'].values() if 'C0-archive' not in s['families']) / 1e6})
    return out


# ------------------------------------------------------------------ Mozaffari cost model (Def. 5) per configuration, from their functions
def mzf_costs():
    p = OUT / 'MZF_DEF5_COST.json'
    if p.exists():
        return json.loads(p.read_text())
    raise SystemExit('run costs07.py with .venv_mzf first')


def kendall(x, y):
    c = d = 0
    for i, j in combinations(range(len(x)), 2):
        s = (x[i] - x[j]) * (y[i] - y[j])
        c += s > 0; d += s < 0
    n = len(x); return (c - d) / (n * (n - 1) / 2) if n > 1 else None


# ------------------------------------------------------------------ Mozaffari-protocol blocks (arm R, robustness)
def load_mzf(block):
    run = json.loads((S6 / block / 'RUN.json').read_text())
    tot = defaultdict(list); per = defaultdict(list); bad = 0; cens = 0
    for k, v in run['status']['runs'].items():
        if not v.get('valid'):
            continue
        with gzip.open(S6 / v['raw'], 'rt') as f:
            for line in f:
                r = json.loads(line)
                if r.get('kind') == 'run_total':
                    tot[(r['label'], r['deployment'])].append((r['run'], r['total_ns'] / 1e9, r['serial_throughput_ops_per_s'], r['censored']))
                elif 'op' in r:
                    if r.get('error') or r.get('ok') is False:
                        bad += 1
                    cens += bool(r.get('censored'))
                    per[(r['label'], r['deployment'], r['op'])].append(r['ns'] / 1e6)
    return tot, per, bad, cens


def analyse_mzf(block):
    tot, per, bad, cens = load_mzf(block); rows, prow = [], []
    for (lab, d), xs in sorted(tot.items()):
        s = np.array([x[1] for x in xs]); th = np.array([x[2] for x in xs]); n = s.size
        h = {9: 2.262, 2: 4.303, 3: 4.303}.get(n - 1, 2.262) * s.std(ddof=1) / math.sqrt(n) if n > 1 else float('nan')
        rows.append({'block': block, 'label': lab, 'deployment': d, 'runs': n, 'mean_total_s': float(s.mean()), 't_lo': float(s.mean() - h), 't_hi': float(s.mean() + h),
                     'sd_s': float(s.std(ddof=1)) if n > 1 else 0.0, 'serial_throughput_ops_s': float(th.mean()), 'any_censored': any(x[3] for x in xs)})
    for (lab, d, op), xs in sorted(per.items()):
        prow.append({'block': block, 'label': lab, 'deployment': d, 'op': op, 'n': len(xs), 'mean_ms': float(np.mean(xs)), 'median_ms': float(np.median(xs)),
                     'mean_s_their_unit': float(np.mean(xs)) / 1000})
    return rows, prow, {'bad_or_error': bad, 'censored': cens}


# ------------------------------------------------------------------ main
def main():
    OUT.mkdir(exist_ok=True)
    summary = {'blocks': {}}
    allm, allh, allr, alla, allo, alls = [], [], [], [], [], []
    for block in ('A_SF1', 'B_SF1', 'C6R_SF1'):
        if not (S6 / block / 'STATUS.json').exists() or json.loads((S6 / block / 'STATUS.json').read_text())['status'] not in ('COMPLETED', 'COMPLETED_WITH_FAILED_INFRASTRUCTURE'):
            summary['blocks'][block] = 'NOT_AVAILABLE'; continue
        data = load_sl(block)
        m, h, r, a = analyse_sl(block, data); allm += m; allh += h; allr += r; alla += a; allo += per_op(block, data)
        alls += storage(block)
        summary['blocks'][block] = {'reps': data['reps'], 'rejected_executions': data['bad'], 'censored': len(data['censored'])}
    wcsv(OUT / 'MIX_METRIC.csv', allm); wcsv(OUT / 'H1_COMPARISONS.csv', allh); wcsv(OUT / 'REGRET.csv', allr); wcsv(OUT / 'AA_FLOOR.csv', alla)
    wcsv(OUT / 'PER_OPERATION.csv', allo); wcsv(OUT / 'STORAGE_FORM_B.csv', alls)
    # cross-arm (version) control A x B: ratio of M per deployment and mix
    ab = []
    mA = {(r['mix'], r['deployment']): r['M_ms'] for r in allm if r['block'] == 'A_SF1' and r.get('M_ms') and r.get('metric') == 'M'}
    mB = {(r['mix'], r['deployment']): r['M_ms'] for r in allm if r['block'] == 'B_SF1' and r.get('M_ms') and r.get('metric') == 'M'}
    for k in sorted(set(mA) & set(mB)):
        ab.append({'mix': k[0], 'deployment': k[1], 'M_A_4112_ms': mA[k], 'M_B_411_ms': mB[k], 'ratio_B_over_A': mB[k] / mA[k]})
    wcsv(OUT / 'VERSION_CONTROL_A_vs_B.csv', ab)
    # rank agreement A vs B (Kendall tau over the 16 Mozaffari configurations, per mix)
    tauAB = {}
    for w in MIXES:
        ks = [f'MZF_{c}' for c in sorted(SP['configurations']) if (w, f'MZF_{c}') in mA and (w, f'MZF_{c}') in mB]
        tauAB[w] = kendall([mA[(w, k)] for k in ks], [mB[(w, k)] for k in ks]) if len(ks) > 2 else None
    # Mozaffari Def. 5 cost vs measured latency (arm A, 16 configurations)
    tau = {}
    try:
        cost = mzf_costs()
        for w in MIXES:
            ks = [c for c in sorted(SP['configurations']) if (w, f'MZF_{c}') in mA]
            tau[w] = {'kendall_tau_def5_vs_measured': kendall([cost[w][c] for c in ks], [mA[(w, f'MZF_{c}')] for c in ks]), 'n': len(ks),
                      'their_choice': SP['MZF'][w], 'measured_best_of_16': min(ks, key=lambda c: mA[(w, f'MZF_{c}')]),
                      'their_choice_rank_measured': sorted(ks, key=lambda c: mA[(w, f'MZF_{c}')]).index(SP['MZF'][w]) + 1}
    except SystemExit as e:
        tau = {'error': str(e)}
    # arm R / robustness
    rr, rp = [], []
    for block in ('R_SF1', 'ROB_SF1'):
        if (S6 / block / 'STATUS.json').exists() and json.loads((S6 / block / 'STATUS.json').read_text())['status'].startswith('COMPLETED'):
            a, b, q = analyse_mzf(block); rr += a; rp += b; summary['blocks'][block] = q
            if block == 'R_SF1':
                alls += storage(block)
        else:
            summary['blocks'][block] = 'NOT_AVAILABLE'
    wcsv(OUT / 'MZF_PROTOCOL_TOTALS.csv', rr); wcsv(OUT / 'MZF_PROTOCOL_PER_OP.csv', rp); wcsv(OUT / 'STORAGE_FORM_B.csv', alls)
    summary.update({'kendall_A_vs_B_16cfg': tauAB, 'def5_vs_measured': tau, 'bootstrap_B': B, 'seed': SEED,
                    'slstats_sha256': __import__('hashlib').sha256((REPO / 'methodology/protocolo_v1/slstats.py').read_bytes()).hexdigest()})
    jdump(OUT / 'ANALYSIS07.json', summary)
    for r in allh:
        if r['a_role'] == 'h1' and r['b_role'] == 'MZF':
            print(r['block'], r['mix'], r.get('metric'), short(r['a']), 'vs', r['b'], r.get('ratio'), r['verdict_H1'])


if __name__ == '__main__':
    main()
