"""B2: descriptive calibration R5 (machine B, TPCX-DL-1.0) against machine A originals (Step 7, frozen protocol), R3 and the
recomputed S2/S3 durations.

    python -B calibrate_r5.py RUNS_DIR CAPSULE_RESULTS_DIR OUT_DIR

Ranking rule R4 (TPCX-DL-1.0, declared before measuring S2): QCR desc, then CML asc. Candidates ranked = the 4 non-A/A variants
(A/A replicas measure noise only). Machine A ranking = Step 7 decision metric (mean read latency over all reads) on the same 4.
A/A floor on B: max over the 2 A/A pairs of the 95% quantile of |ln(CML_aa/CML_base)| over a paired, repetition-stratified
bootstrap (B=2000, seed 20261124), as in Step 7 (AA_NOISE_BY_SCALE uses the same construction on the decision metric).
Tie set = candidates whose metric is within the floor of the best. Kendall tau-b on the 4 candidates.
R5: descriptive; P1 only if the reference ranking inverts beyond the A/A floor AND the parity report shows a config difference.
R3: 3 repetitions only if, in S1, reps 1-3 reproduce the ranking and tie set of reps 1-5 with tau >= 0.9 AND the S3 projection
with 5 repetitions exceeds the P3 ceiling (120 h). Otherwise 5.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dl_core as D  # noqa: E402

CAND = ['h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw']
AA = [('h_119222012d4e', 'h_119222012d4e_aa'), ('b_tpcx_logical_raw', 'b_tpcx_logical_raw_aa')]
T_MS = 10000.0
STATIONS = {'S0': 2, 'S1': 20, 'S2': 200, 'S3': 500}
P3_CEILING_H = 120.0


def kendall_tau_b(a, b):
    """a, b: dict item -> score (lower = better)."""
    items = sorted(a); c = d = ta = tb = 0
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            x = np.sign(a[items[i]] - a[items[j]]); y = np.sign(b[items[i]] - b[items[j]])
            if x == 0 and y == 0:
                continue
            if x == 0:
                ta += 1
            elif y == 0:
                tb += 1
            elif x == y:
                c += 1
            else:
                d += 1
    den = math.sqrt((c + d + ta) * (c + d + tb))
    return (c - d) / den if den else 1.0


def load_b(run_dir, reps=None):
    rows = list(csv.DictReader(open(run_dir / 'RAW_RECORDS_tpcx_dl.csv')))
    if reps:
        rows = [r for r in rows if int(r['rep']) in reps]
    st = json.loads((run_dir / 'CAMPAIGN_STATE.json').read_text())
    return rows, st


def per_variant_b(rows):
    by = defaultdict(list)
    for r in rows:
        by[r['variant']].append(r)
    return {v: D.capped_metrics(x, T_MS) for v, x in by.items()}, by


def floor_b(by, B=2000, seed=20261124):
    rng = np.random.default_rng(seed); worst = 0.0; per = {}
    for base, aa in AA:
        reps = sorted({int(r['rep']) for r in by[base]})
        xb = {k: np.array([float(r['capped_latency_ms']) for r in by[base] if int(r['rep']) == k and r['status'] in ('completed_correct', 'timeout')]) for k in reps}
        xa = {k: np.array([float(r['capped_latency_ms']) for r in by[aa] if int(r['rep']) == k and r['status'] in ('completed_correct', 'timeout')]) for k in reps}
        sa, sb = [], []
        for k in reps:
            ia = rng.integers(0, xa[k].size, size=(B, xa[k].size)); ib = rng.integers(0, xb[k].size, size=(B, xb[k].size))
            sa.append(xa[k][ia]); sb.append(xb[k][ib])
        ln = np.abs(np.log(np.concatenate(sa, 1).mean(1) / np.concatenate(sb, 1).mean(1)))
        q = float(np.quantile(ln, 0.95)); per[f'{aa}/{base}'] = (math.exp(q) - 1) * 100; worst = max(worst, q)
    return (math.exp(worst) - 1) * 100, per


def rank_r4(m):
    """QCR desc, CML asc -> score for tau (lower better): (-QCR, CML)."""
    order = sorted(CAND, key=lambda v: (-m[v]['QCR_pct'], m[v]['CML_ms']))
    return order, {v: (-m[v]['QCR_pct']) * 1e9 + m[v]['CML_ms'] for v in CAND}


def tie_set(score_ms, floor_pct, order):
    best = score_ms[order[0]]
    return sorted(v for v in CAND if score_ms[v] <= best * (1 + floor_pct / 100))


def load_a(capsule, scale):
    rows = list(csv.DictReader(gzip.open(capsule / f'analysis/RAW_RECORDS_tpcx_{scale}.csv.gz', 'rt')))
    by = defaultdict(list)
    for r in rows:
        by[r['deployment_id']].append(float(r['elapsed_ms']))
    mean = {v: float(np.mean(x)) for v, x in by.items()}
    floor = {r['scale']: float(r['aa_noise_floor_pct']) for r in csv.DictReader(open(capsule / 'analysis/AA_NOISE_BY_SCALE.csv')) if r['benchmark'] == 'tpcx'}[scale]
    thr = {r['variant']: float(r['ingest_events_per_second_mean']) for r in csv.DictReader(open(capsule / 'analysis/THROUGHPUT_BY_SCALE.csv'))
           if r['benchmark'] == 'tpcx' and r['scale'] == scale}
    return mean, floor, thr


def calibrate(run_dir, capsule, scale):
    rows, st = load_b(run_dir)
    m, by = per_variant_b(rows)
    fl, flper = floor_b(by)
    order_b, score_b = rank_r4(m)
    cml_b = {v: m[v]['CML_ms'] for v in m}
    mean_a, floor_a, thr_a = load_a(capsule, scale)
    order_a = sorted(CAND, key=lambda v: mean_a[v])
    ev_b = defaultdict(list)
    for r in st['runs'].values():
        if r.get('status') == 'DONE' and r['window_guard']['passed']:
            ev_b[r['variant']].append(r['events_per_second'])
    res = {'scale': scale, 'protocol_version': D.PROTOCOL_VERSION, 'machine_id': 'B', 'deviation_ids': D.DEVIATION_IDS,
           'reference': 'machine A, Step 7 frozen protocol (no deadline, frozen outbox, compaction guard)',
           'ranking_B_R4': order_b, 'ranking_A_mean': order_a, 'kendall_tau_b': kendall_tau_b({v: score_b[v] for v in CAND}, {v: mean_a[v] for v in CAND}),
           'floor_B_pct': fl, 'floor_B_pairs_pct': flper, 'floor_A_pct': floor_a,
           'tie_set_B': tie_set(cml_b, fl, order_b), 'tie_set_A': tie_set(mean_a, floor_a, order_a),
           'per_variant': {v: {'B_QCR_pct': m[v]['QCR_pct'], 'B_TR_pct': m[v]['TR_pct'], 'B_CML_ms': m[v]['CML_ms'],
                               'B_p95_capped_ms': m[v]['p95_capped_ms'], 'B_p99_capped_ms': m[v]['p99_capped_ms'],
                               'A_mean_ms': mean_a.get(v), 'ratio_B_over_A': m[v]['CML_ms'] / mean_a[v] if v in mean_a else None,
                               'B_ingest_ev_s_mean': float(np.mean(ev_b[v])) if ev_b[v] else None, 'A_ingest_ev_s_mean': thr_a.get(v),
                               'ingest_ratio_B_over_A': (float(np.mean(ev_b[v])) / thr_a[v]) if ev_b[v] and v in thr_a else None}
                           for v in sorted(m)}}
    # inversion beyond the A/A floor among the reference candidates?
    inv = []
    for i, x in enumerate(CAND):
        for y in CAND[i + 1:]:
            a_says = mean_a[x] < mean_a[y]; b_says = cml_b[x] < cml_b[y]
            gap_a = abs(mean_a[x] / mean_a[y] - 1) * 100; gap_b = abs(cml_b[x] / cml_b[y] - 1) * 100
            if a_says != b_says and gap_a > floor_a and gap_b > fl:
                inv.append({'pair': [x, y], 'gap_A_pct': gap_a, 'gap_B_pct': gap_b})
    res['inversions_beyond_floor'] = inv
    res['R5_outcome'] = 'DESCRIPTIVE_CONTINUE' if not inv else 'INVERSION_BEYOND_FLOOR -> check parity report (P1 only with a config difference)'
    return res


def r3(run_dir):
    rows5, _ = load_b(run_dir); rows3, _ = load_b(run_dir, reps={1, 2, 3})
    m5, by5 = per_variant_b(rows5); m3, by3 = per_variant_b(rows3)
    o5, s5 = rank_r4(m5); o3, s3 = rank_r4(m3)
    f5, _ = floor_b(by5); f3, _ = floor_b(by3)
    t5 = tie_set({v: m5[v]['CML_ms'] for v in CAND}, f5, o5); t3 = tie_set({v: m3[v]['CML_ms'] for v in CAND}, f3, o3)
    tau = kendall_tau_b({v: s3[v] for v in CAND}, {v: s5[v] for v in CAND})
    return {'ranking_5': o5, 'ranking_3': o3, 'tie_set_5': t5, 'tie_set_3': t3, 'tau_3_vs_5': tau, 'floor_5_pct': f5, 'floor_3_pct': f3,
            'reproduces': (o3 == o5 or tau >= 0.9) and t3 == t5 and tau >= 0.9}


def project(runs_dir):
    """Recomputed durations from the MEASURED per-phase costs at S0/S1 (power law in the number of stations per phase)."""
    ph = {}
    for sc in ('S0', 'S1'):
        st = json.loads((runs_dir / f'{sc}_campaign/CAMPAIGN_STATE.json').read_text())
        per = defaultdict(lambda: defaultdict(list))
        for r in st['runs'].values():
            if r.get('status') == 'DONE':
                for k, v in r['phases'].items():
                    per[r['variant']][k].append(v)
        seeds = {lab: sum(s['phases'].values()) for lab, s in st['seeds'].items()}
        rest = [x['seconds'] for x in st.get('restarts', [])]
        ph[sc] = {'runs': {v: {k: float(np.mean(x)) for k, x in d.items()} for v, d in per.items()}, 'seeds': seeds, 'restart': float(np.mean(rest))}
    out = {}
    for target in ('S2', 'S3'):
        g = math.log(STATIONS[target] / STATIONS['S1']) / math.log(STATIONS['S1'] / STATIONS['S0'])   # exponent wrt the S0->S1 step
        per_variant = {}
        for v, d1 in ph['S1']['runs'].items():
            d0 = ph['S0']['runs'][v]; tot = 0.0
            for k, x1 in d1.items():
                x0 = max(d0.get(k, x1), 1e-3)
                growth = max(x1 / x0, 1.0)                        # never assume a phase gets cheaper with scale
                tot += x1 * growth ** g
            per_variant[v] = tot
        seed = sum(ph['S1']['seeds'][v] * max(ph['S1']['seeds'][v] / max(ph['S0']['seeds'][v], 1e-3), 1.0) ** g for v in ph['S1']['seeds'])
        restart = ph['S1']['restart']
        out[target] = {}
        for reps in (5, 3):
            total = reps * (sum(per_variant.values()) + restart) + seed
            out[target][f'{reps}_reps_hours'] = total / 3600
        out[target]['per_run_seconds'] = per_variant; out[target]['seed_seconds_total'] = seed; out[target]['exponent_vs_S0_S1_step'] = g
    out['basis'] = 'each phase extrapolated as x_S1 * (x_S1/x_S0)^g, g = log(stations ratio)/log(10); growth floored at 1 (conservative)'
    out['measured_phases'] = ph
    return out


def main():
    runs, capsule, out = map(Path, sys.argv[1:4]); out.mkdir(parents=True, exist_ok=True)
    cal = {sc: calibrate(runs / f'{sc}_campaign', capsule, sc) for sc in ('S0', 'S1')}
    r3res = r3(runs / 'S1_campaign'); proj = project(runs)
    s3_5 = proj['S3']['5_reps_hours']
    reps = 3 if (r3res['reproduces'] and s3_5 > P3_CEILING_H) else 5
    decision = {'R3_repetitions': reps, 'R3_rule': 'reps 1-3 reproduce ranking+tie set of 1-5 (tau>=0.9) AND S3 projection with 5 reps > 120 h',
                'R3_condition_reproduces': r3res['reproduces'], 'R3_condition_S3_5reps_over_120h': s3_5 > P3_CEILING_H,
                'S2_hours_projected': proj['S2'][f'{reps}_reps_hours'], 'S3_hours_projected': proj['S3'][f'{reps}_reps_hours'],
                'P3_S3_over_120h_with_decided_reps': proj['S3'][f'{reps}_reps_hours'] > P3_CEILING_H}
    (out / 'CALIBRATION_R5.json').write_text(json.dumps(cal, indent=1, default=float))
    (out / 'R3_DECISION.json').write_text(json.dumps({'r3': r3res, 'projection': proj, 'decision': decision}, indent=1, default=float))
    with (out / 'CALIBRATION_R5_TABLE.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['protocol_version', 'machine_id', 'deviation_ids', 'scale', 'variant', 'B_QCR_pct', 'B_TR_pct', 'B_CML_ms',
                                       'B_p95_capped_ms', 'B_p99_capped_ms', 'A_mean_ms', 'ratio_B_over_A', 'B_ingest_ev_s', 'A_ingest_ev_s', 'ingest_ratio_B_over_A'])
        for sc, c in cal.items():
            for v, x in c['per_variant'].items():
                w.writerow([D.PROTOCOL_VERSION, 'B', D.DEVIATION_IDS, sc, v, x['B_QCR_pct'], x['B_TR_pct'], x['B_CML_ms'], x['B_p95_capped_ms'],
                            x['B_p99_capped_ms'], x['A_mean_ms'], x['ratio_B_over_A'], x['B_ingest_ev_s_mean'], x['A_ingest_ev_s_mean'], x['ingest_ratio_B_over_A']])
    for sc, c in cal.items():
        print(sc, 'B', c['ranking_B_R4'], 'A', c['ranking_A_mean'], 'tau', round(c['kendall_tau_b'], 3), 'tieB', c['tie_set_B'], 'tieA', c['tie_set_A'],
              'floorB', round(c['floor_B_pct'], 2), c['R5_outcome'])
    print('R3', json.dumps(r3res, default=float)); print('DECISION', json.dumps(decision, default=float))


if __name__ == '__main__':
    main()
