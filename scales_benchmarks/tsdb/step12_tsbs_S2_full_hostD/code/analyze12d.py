"""Step 12-E (machine D): TSBS-DL-1.2 S2 analysis, full universe (26 variants, viable space 24), both cohorts.

Implements the frozen rules of PROTOCOL_TSBS_DL_1_2_FREEZE.json (written after the freeze; structure adapted from machine C's
analyze12_C.py so that S2 (D) and S3 (C) are computed the same way; hash recorded in ANALYSIS.json):
  * metrics10 (frozen): QCR/TR/ER/IR/CML, uniform class weights, per repetition, t intervals; paired bootstrap over the
    5 repetitions (B = 2000); tie = metrics10.verdict == TIE; A/A floor = H1 vs H1-AA in this campaign.
  * primary analysis: rounds 1-6, all 26 variants (rounds 7-12 exist only for the 8 Step 10 variants, used by R8).
  * R9 per cohort over the 24-variant viable space; R10 strict + epsilon fronts, objectives (CML per cohort, live storage bytes,
    load seconds at D), 2-objective sensitivity; eps = (A/A floor, 0.02, 0.0496).
  * R8 on the 8 Step 10 variants: rounds 1-3 and 1-6 vs 1-12 (tau-b >= 0.8, same tie set with the best, |CML_k/CML_12 - 1|
    < Step 10 A/A floor of the cohort, every variant); tie verdicts use the D 12-round A/A floor (freeze R8.aa_floor).
  * R7 replication A x D (descriptive): Step 10 S2 at A (runs/S2) vs D rounds 1-6, 8 variants; unpaired bootstrap over
    repetitions (B = 2000, seed 20261219), geometric mean per cohort, Kendall tau, tie set with the best per machine.
  * post-hoc descriptive sensitivity (NOT a frozen rule, labelled as such): exclusion of timed records within +-300 s of a
    sample in which a non-experiment container (main-server-*) used > 10 % CPU (manifests/OTHER_CONTAINERS.jsonl).
    python analyze12d.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
S12 = HERE.parent
TS = S12.parent
S10 = TS / 'step10_tsbs_deadline'
sys.path.insert(0, str(S10 / 'code'))
sys.path.insert(0, str(TS.parents[1] / 'methodology/protocolo_v1'))
import metrics10 as MX  # noqa: E402
import method_eval as ME  # noqa: E402

FZP = S12 / 'PROTOCOL_TSBS_DL_1_2_FREEZE.json'
FZ = json.loads(FZP.read_text())
FZ11 = json.loads((TS / 'step12_tsbs_S2_full_hostA/PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
AL = {v['alias']: v['label'] for v in FZ11['universe']['variants']}
INV = {v: k for k, v in AL.items()}
VIABLE = [v['alias'] for v in FZ11['universe']['variants'] if v['in_viable_space']]
HB = [INV[l] for l in FZ11['universe']['hbench']['members_in_selector_order']]
STEP10_AL = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B', 'H1-AA']
RANKED10 = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B']          # analyze10.RANKED (Step 10 R4 subset)
EPS_W = 0.049597024178549276
EPS_S = 0.02
T = float(FZ['deadline_s'])
DEV = FZ['deviation_ids']['S2_D']
OUT = S12 / 'analysis'
OBJ3 = ('read', 'storage', 'write'); OBJ2 = ('read', 'storage')
RUN = S12 / 'runs' / FZ['s2']['run']
assert len(AL) == 26 and len(VIABLE) == 24 and HB == ['H1', 'H2', 'H3', 'H4', 'H5']


def tag(d, campaign='step12', scope='natural+aligned'):
    return {'protocol_version': FZ['protocol_version'], 'machine_id': 'D', 'cohort_scope': scope, 'deviation_ids': DEV,
            'source_campaign': campaign, 'scale': 'S2', 'deadline_s': T, **d}


def r6(x):
    return None if x is None else (round(x, 6) if isinstance(x, float) else x)


def wcsv(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def rows_of(p):
    out = []
    with p.open() as f:
        for r in csv.DictReader(f):
            if r['phase'] != 'timed':
                continue
            r['capped_s'] = float(r['capped_s']) if r['capped_s'] not in ('', None) else None
            r['elapsed_s'] = float(r['elapsed_s']); r['round'] = int(r['round']); out.append(r)
    return out


def jl(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:  # noqa: BLE001
        return d


def summarise(rows, aliases, cohort):
    """per-variant uniform metrics + per-rep CML for one cohort."""
    summ, met = {}, {}
    for a in aliases:
        rs = [r for r in rows if r['cohort'] == cohort and r['alias'] == a]
        if rs:
            summ[a] = MX.uniform(rs); met[a] = {rep: v['CML_u_s'] for rep, v in MX.per_rep(rs).items()}
    return summ, met


def r4_tie(summ, met, ranked, floor_abs_ln=None, floor_pair=('H1', 'H1-AA')):
    boot = MX.rep_bootstrap(met, list(met))
    fl = MX.aa_floor(boot, *floor_pair) if all(x in met for x in floor_pair) else None
    fln = floor_abs_ln if floor_abs_ln is not None else fl['abs_ln']
    order = MX.r4_order({a: summ[a] for a in ranked if a in summ}); best = order[0]
    vs = {a: (MX.ratio(boot, a, best), None) for a in order[1:]}
    vs = {a: (rr, MX.verdict(rr, fln)) for a, (rr, _) in vs.items()}
    tie = sorted({best} | {a for a, (_, v) in vs.items() if v == 'TIE'})
    return {'boot': boot, 'floor': fl, 'floor_abs_ln_used': fln, 'order': order, 'best': best, 'vs_best': vs, 'tie': tie}


def pareto(space, objs, eps):
    strict = ME.measured_pareto(space, objs)

    def edom(a, b):
        return all(a[o] <= b[o] * (1 + eps[o]) for o in objs) and any(a[o] * (1 + eps[o]) < b[o] for o in objs)
    nf = sorted(v for v in space if not any(edom(space[u], space[v]) for u in space if u != v))
    hb = [h for h in HB if h in space]
    return {'objectives': list(objs), 'eps': {o: eps[o] for o in objs}, 'strict_front': strict, 'strict_size': len(strict),
            'hbench_on_strict': sorted(set(strict) & set(hb)), 'strict_retention': len(set(strict) & set(hb)) / len(strict) if strict else None,
            'eps_front': nf, 'eps_size': len(nf), 'hbench_on_eps': sorted(set(nf) & set(hb)),
            'eps_retention': len(set(nf) & set(hb)) / len(nf) if nf else None}


def r9_block(rows, cohort, cen=None):
    summ, met = summarise(rows, list(AL), cohort)
    x = r4_tie(summ, met, VIABLE)
    order, best, tie = x['order'], x['best'], x['tie']
    cml = lambda a: summ[a]['CML_u_s']  # noqa: E731
    q1 = lambda a: round(summ[a]['QCR_u'], 1)  # noqa: E731
    bhb = [a for a in order if a in HB][0]
    res = {'aa_floor_pct': x['floor']['pct'], 'aa_floor_abs_ln': x['floor']['abs_ln'], 'r4_order_viable': order, 'best': best,
           'best_label': AL[best], 'best_CML_u_s': cml(best), 'best_QCR_u': summ[best]['QCR_u'], 'tie_set_with_best': tie,
           'best_hbench_member_R4': bhb, 'regret_primary': cml(bhb) / cml(best) - 1, 'regret_primary_pct': 100 * (cml(bhb) / cml(best) - 1),
           'regret_QCR_diff_pp': summ[bhb]['QCR_u'] - summ[best]['QCR_u'],
           'Ibest': best in HB, 'Ibest_AA': bool(set(HB) & set(tie)),
           'Inear': any(q1(h) == q1(best) and cml(h) <= 1.05 * cml(best) for h in HB if h in summ),
           'rank1_tied': HB[0] in tie, 'top3': best in HB[:3] or bool(set(HB[:3]) & set(tie)),
           'hbench_ranks_in_universe': {h: order.index(h) + 1 for h in HB if h in order}}
    if cen is not None:
        unc = [c['query_class'] for c in cen if c['cohort'] == cohort and c['uncensored_in_every_variant']]
        if unc:
            s2 = {a: MX.uniform([r for r in rows if r['cohort'] == cohort and r['alias'] == a and r['query_class'] in unc]) for a in VIABLE}
            o2 = MX.r4_order(s2); b2 = o2[0]; h2 = [a for a in o2 if a in HB][0]
            res['regret_uncensored_classes_descriptive'] = {
                'note': 'R9 secondary regret is defined for S3 only; reported for S2 as description', 'classes': unc,
                'best': b2, 'best_hbench_member': h2, 'regret': s2[h2]['CML_u_s'] / s2[b2]['CML_u_s'] - 1}
    return res, summ, met, x


def analyse():
    man = json.loads((RUN / 'RUN.json').read_text())
    allrows = rows_of(RUN / 'raw_records.csv')
    rows = [r for r in allrows if r['round'] <= 6]                                     # primary analysis
    cohorts = [c for c in ('natural', 'aligned') if any(r['cohort'] == c for r in rows)]
    present = sorted({r['alias'] for r in rows}); assert set(present) == set(AL), set(AL) ^ set(present)
    assert {r['alias'] for r in allrows if r['round'] > 6} == set(STEP10_AL)
    res = {'run': RUN.name, 'rounds_primary': '1-6', 'records_timed_total': len(allrows), 'records_primary': len(rows)}
    # ---- class table
    by = defaultdict(list)
    for r in rows:
        by[(r['alias'], r['cohort'], r['query_class'])].append(r)
    cls = []
    for (a, c, q), rs in sorted(by.items()):
        m = MX.cell(rs, T)
        cls.append(tag({'cohort': c, 'query_class': q, 'template': q[1:], 'variant': AL[a], 'alias': a,
                        **{k: r6(v) for k, v in m.items() if k != 'counts'}, 'counts': json.dumps(m['counts'], sort_keys=True)}))
    wcsv(OUT / 'CLASS_TABLE.csv', cls)
    # ---- censoring per class
    cen = []
    for c in cohorts:
        for q in sorted({r['query_class'] for r in rows if r['cohort'] == c}):
            trs = {x['alias']: x['TR'] for x in cls if x['cohort'] == c and x['query_class'] == q}
            cen.append(tag({'cohort': c, 'query_class': q, 'variants': len(trs), 'variants_with_censoring': sum(v > 0 for v in trs.values()),
                            'variants_fully_censored': sum(v >= 100 for v in trs.values()), 'TR_min': r6(min(trs.values())),
                            'TR_max': r6(max(trs.values())), 'TR_mean': r6(float(np.mean(list(trs.values())))),
                            'censoring_class': ('none' if max(trs.values()) == 0 else 'full_all_variants' if min(trs.values()) >= 100 else 'partial'),
                            'uncensored_in_every_variant': max(trs.values()) == 0}))
    wcsv(OUT / 'CENSORING_BY_CLASS.csv', cen)
    # ---- aggregate
    agg = []
    for c in cohorts:
        for a in AL:
            rs = [r for r in rows if r['cohort'] == c and r['alias'] == a]
            u = MX.uniform(rs); pooled = MX.cell(rs, T); pr = MX.per_rep(rs)
            tq = MX.t_interval([v['QCR_u'] for v in pr.values()]); tc = MX.t_interval([v['CML_u_s'] for v in pr.values()])
            agg.append(tag({'cohort': c, 'variant': AL[a], 'alias': a, 'in_viable_space': a in VIABLE, 'hbench_rank': HB.index(a) + 1 if a in HB else None,
                            'N': pooled['N'], 'QCR_u': r6(u['QCR_u']), 'TR_u': r6(u['TR_u']), 'ERR_u': r6(u['ERR_u']), 'CML_u_s': r6(u['CML_u_s']),
                            'QCR_pooled': r6(pooled['QCR']), 'TR_pooled': r6(pooled['TR']), 'IR_pooled': r6(pooled['IR']),
                            'CML_pooled_s': r6(pooled['CML_s']), 'p50_capped_s': r6(pooled['p50_capped_s']),
                            'p95_capped_s': r6(pooled['p95_capped_s']), 'p99_capped_s': r6(pooled['p99_capped_s']),
                            'p95_censored': pooled['p95_censored'], 'p99_censored': pooled['p99_censored'],
                            'CML_u_rep_mean_s': r6(tc and tc['mean']), 'CML_u_t95_lo_s': r6(tc and tc['t_lo']), 'CML_u_t95_hi_s': r6(tc and tc['t_hi']),
                            'QCR_u_rep_mean': r6(tq and tq['mean']), 'QCR_u_t95_lo': r6(tq and tq['t_lo']), 'QCR_u_t95_hi': r6(tq and tq['t_hi']),
                            'reps': len(pr)}))
    wcsv(OUT / 'AGGREGATE.csv', agg)
    A = {(x['cohort'], x['alias']): x for x in agg}
    # ---- R4 / R9
    r9, rank, con, blocks = {}, [], [], {}
    for c in cohorts:
        b, summ, met, x = r9_block(rows, c, cen); r9[c] = b; blocks[c] = (summ, met, x)
        for i, a in enumerate(x['order'], 1):
            rr, v = x['vs_best'].get(a, (None, 'BEST'))
            rank.append(tag({'cohort': c, 'rank_R4': i, 'alias': a, 'variant': AL[a], 'hbench_rank': HB.index(a) + 1 if a in HB else None,
                             'QCR_u': r6(summ[a]['QCR_u']), 'CML_u_s': r6(summ[a]['CML_u_s']), 'CML_ratio_vs_best': r6(rr and rr['ratio']),
                             'ci95_lo': r6(rr and rr['ci_lo']), 'ci95_hi': r6(rr and rr['ci_hi']), 'verdict_vs_best': v,
                             'in_tie_set': a in x['tie'], 'QCR_diff_vs_best_pp': r6(summ[a]['QCR_u'] - summ[x['best']]['QCR_u'])}))
        pairs = [(h, 'B') for h in HB] + [(h, 'Raw') for h in HB] + [('H1', 'H1-AA')]
        for a, bb in pairs:
            rr = MX.ratio(x['boot'], a, bb)
            con.append(tag({'cohort': c, 'a': a, 'b': bb, 'role': 'aa_control' if bb == 'H1-AA' else f'vs_{bb}',
                            'CML_ratio': r6(rr['ratio']), 'ci95_lo': r6(rr['ci_lo']), 'ci95_hi': r6(rr['ci_hi']),
                            'aa_floor_pct': r6(x['floor']['pct']), 'verdict': MX.verdict(rr, x['floor']['abs_ln']),
                            'QCR_diff_pp': r6(A[(c, a)]['QCR_u'] - A[(c, bb)]['QCR_u'])}))
    wcsv(OUT / 'RANKING_R4.csv', rank); wcsv(OUT / 'CONTRASTS.csv', con)
    res['R9'] = r9
    # ---- R10
    lt = json.loads((S12 / 'LOAD_TIMES.json').read_text())['variants']
    sto = json.loads((S12 / 'STORAGE_S2.json').read_text())['variants']
    raw_s = lt[AL['Raw']]['load_seconds']
    obj_rows, par = [], {}
    for c in cohorts:
        sp = {}
        for a in VIABLE:
            sp[a] = {'read': A[(c, a)]['CML_u_s'], 'storage': sto[AL[a]]['live_bytes'], 'write': lt[AL[a]]['load_seconds']}
            obj_rows.append(tag({'cohort': c, 'alias': a, 'variant': AL[a], 'in_hbench': a in HB, 'read_CML_u_s': sp[a]['read'],
                                 'storage_live_bytes': sp[a]['storage'], 'write_load_seconds_D': sp[a]['write'],
                                 'write_calibrated_vs_Raw_D': r6(sp[a]['write'] / raw_s), 'loader_machine': 'D'}))
        eps = {'read': r9[c]['aa_floor_pct'] / 100, 'storage': EPS_S, 'write': EPS_W}
        par[c] = {'three_objectives': pareto(sp, OBJ3, eps), 'two_objectives_sensitivity': pareto(sp, OBJ2, eps)}
    wcsv(OUT / 'PARETO_OBJECTIVES.csv', obj_rows)
    # write-tolerance sensitivity: pairs (Step 6 S2 calibration load, Step 12 S2 load at D), 26 variants
    pairs = []
    for l, v in lt.items():
        r6j = jl(TS / f'step06_storage_calibration/calibration/tsbs/S2/{l}/RESULT.json', {})
        t6 = None
        try:
            t6 = r6j['loads']['load']['load_seconds_total'] if 'load_seconds_total' in r6j['loads']['load'] else None
        except Exception:  # noqa: BLE001
            t6 = None
        if t6 is None:
            with (TS / 'step06_storage_calibration/analysis/LOAD_OPERATIONAL_METRICS.csv').open() as f:
                for x in csv.DictReader(f):
                    if x['benchmark'] == 'tsbs' and x['scale'] == 'S2' and x['deployment'] == l:
                        t6 = float(x['load_seconds_total'])
        if t6:
            pairs.append(abs(math.log(v['load_seconds'] / t6)))
    eps_w_s2 = float(math.exp(np.quantile(pairs, 0.95)) - 1) if len(pairs) >= 20 else None
    res['R10'] = par
    res['R10_write_tolerance_sensitivity'] = {
        'pairs': len(pairs), 'eps_write_S2_pairs': eps_w_s2,
        'note': 'Step 6 S2 calibration loads were run on another machine than D: the pair ratio mixes loader noise and machine speed; reported, not used for the primary fronts',
        'fronts': {c: pareto({a: {'read': A[(c, a)]['CML_u_s'], 'storage': sto[AL[a]]['live_bytes'], 'write': lt[AL[a]]['load_seconds']} for a in VIABLE},
                             OBJ3, {'read': r9[c]['aa_floor_pct'] / 100, 'storage': EPS_S, 'write': eps_w_s2}) for c in cohorts} if eps_w_s2 else None}
    res['load_time_raw_seconds_D'] = raw_s
    # ---- R8 (8 Step 10 variants; rounds 1-3, 1-6 vs 1-12)
    fl10 = jl(S10 / 'runs/S2/analysis/ANALYSIS.json', {})['aa_floor_pct']
    r8, r8rows = {}, []
    for c in cohorts:
        rs8 = [r for r in allrows if r['cohort'] == c and r['alias'] in STEP10_AL]
        s12, m12 = summarise(rs8, STEP10_AL, c); x12 = r4_tie(s12, m12, RANKED10)
        r8[c] = {'aa_floor_12_rounds_pct': x12['floor']['pct'], 'order_12': x12['order'], 'tie_12': x12['tie'],
                 'step10_aa_floor_pct': fl10[c], 'k': {}}
        for k in (3, 6):
            sk, mk = summarise([r for r in rs8 if r['round'] <= k], STEP10_AL, c)
            xk = r4_tie(sk, mk, RANKED10, floor_abs_ln=x12['floor']['abs_ln'])
            tau = MX.kendall_tau(xk['order'], x12['order'])
            dev = {a: sk[a]['CML_u_s'] / s12[a]['CML_u_s'] - 1 for a in STEP10_AL}
            within = {a: abs(d) < fl10[c] / 100 for a, d in dev.items()}
            ok = tau >= 0.8 and xk['tie'] == x12['tie'] and all(within.values())
            r8[c]['k'][k] = {'order': xk['order'], 'tie': xk['tie'], 'tau_b': tau, 'same_tie_set': xk['tie'] == x12['tie'],
                             'all_within_step10_floor': all(within.values()), 'max_abs_dev_pct': 100 * max(abs(d) for d in dev.values()),
                             'label': 'validated' if ok else 'declared limitation'}
            for a in STEP10_AL:
                r8rows.append(tag({'cohort': c, 'rounds': f'1-{k}', 'alias': a, 'CML_k_s': r6(sk[a]['CML_u_s']), 'CML_12_s': r6(s12[a]['CML_u_s']),
                                   'rel_dev_pct': r6(100 * dev[a]), 'step10_aa_floor_pct': r6(fl10[c]), 'within_floor': within[a]}, scope=c))
    wcsv(OUT / 'R8_ROUNDS.csv', r8rows); res['R8'] = r8
    # ---- R7 replication A x D (8 variants, rounds 1-6)
    rowsA = rows_of(S10 / 'runs/S2/raw_records.csv')
    rng = np.random.default_rng(20261219)
    rep_rows, r7 = [], {}
    for c in cohorts:
        sD, mD = summarise(rows, STEP10_AL, c); sA, mA = summarise(rowsA, STEP10_AL, c)
        xD = r4_tie(sD, mD, RANKED10); xA = r4_tie(sA, mA, RANKED10)
        lr = []
        for a in STEP10_AL:
            vD = np.array(list(mD[a].values())); vA = np.array(list(mA[a].values()))
            bD = vD[rng.integers(0, len(vD), size=(2000, len(vD)))].mean(axis=1); bA = vA[rng.integers(0, len(vA), size=(2000, len(vA)))].mean(axis=1)
            lo, hi = np.quantile(bD / bA, [0.025, 0.975]); pt = sD[a]['CML_u_s'] / sA[a]['CML_u_s']; lr.append(math.log(pt))
            rep_rows.append(tag({'cohort': c, 'alias': a, 'variant': AL[a], 'CML_u_s_D': r6(sD[a]['CML_u_s']), 'CML_u_s_A': r6(sA[a]['CML_u_s']),
                                 'ratio_D_over_A': r6(pt), 'ci95_lo': r6(float(lo)), 'ci95_hi': r6(float(hi)),
                                 'QCR_u_D': r6(sD[a]['QCR_u']), 'QCR_u_A': r6(sA[a]['QCR_u']), 'reps_D': len(vD), 'reps_A': len(vA)},
                                campaign='step10(A)+step12(D)', scope=c))
        r7[c] = {'geomean_ratio_D_over_A': math.exp(sum(lr) / len(lr)), 'order_D': xD['order'], 'order_A': xA['order'],
                 'kendall_tau_b': MX.kendall_tau(xD['order'], xA['order']), 'tie_set_D': xD['tie'], 'tie_set_A': xA['tie'],
                 'same_best': xD['best'] == xA['best'], 'same_tie_set': xD['tie'] == xA['tie'],
                 'aa_floor_pct_D_8var': xD['floor']['pct'], 'aa_floor_pct_A_8var': xA['floor']['pct']}
    wcsv(OUT / 'REPLICATION_A_x_D.csv', rep_rows); res['R7_replication_A_x_D'] = r7
    # ---- post-hoc sensitivity: interference of non-experiment containers
    spikes = []
    for l in (S12 / 'manifests/OTHER_CONTAINERS.jsonl').open():
        o = json.loads(l)
        try:
            if float(o['s']['cpu'].rstrip('%')) > 10:
                spikes.append(datetime.fromisoformat(o['utc'].replace('Z', '+00:00')))
        except Exception:  # noqa: BLE001
            pass
    w = timedelta(seconds=300)
    def near(r):
        t = datetime.fromisoformat(r['utc'])
        return any(abs((t - s).total_seconds()) <= w.total_seconds() for s in spikes)
    spikes.sort()
    keep = [r for r in rows if not near(r)]
    sens = {'rule': 'post-hoc, descriptive: drop timed records (rounds 1-6) within +-300 s of a main-server-* sample with CPU > 10 %',
            'spike_samples': len(spikes), 'records_kept': len(keep), 'records_dropped': len(rows) - len(keep), 'per_cohort': {}}
    for c in cohorts:
        try:
            b, *_ = r9_block(keep, c)
            sens['per_cohort'][c] = {k: b[k] for k in ('best', 'tie_set_with_best', 'best_hbench_member_R4', 'regret_primary_pct', 'Ibest',
                                                       'Ibest_AA', 'Inear', 'rank1_tied', 'top3', 'aa_floor_pct')}
            sens['per_cohort'][c]['same_best_as_primary'] = b['best'] == r9[c]['best']
            sens['per_cohort'][c]['same_tie_set_as_primary'] = b['tie_set_with_best'] == r9[c]['tie_set_with_best']
            sens['per_cohort'][c]['tau_vs_primary'] = MX.kendall_tau(b['r4_order_viable'], r9[c]['r4_order_viable'])
        except Exception as e:  # noqa: BLE001
            sens['per_cohort'][c] = {'error': repr(e)}
    res['sensitivity_other_containers'] = sens
    # ---- windows
    walls = []
    for rep, x in man['repetitions'].items():
        for att in x['attempts']:
            walls.append(tag({'rep': int(rep), 'attempt': att['attempt'], 'status': att['status'], **att['timers_s'],
                              **{f'n_{k}': v for k, v in (att.get('status_counts') or {}).items()},
                              'guard_passed': (att.get('isolation_guard') or {}).get('passed'),
                              'infra_passed': (att.get('infrastructure') or {}).get('passed')}))
    wcsv(OUT / 'WINDOWS.csv', walls)
    res['windows'] = {'valid': sum(w_['status'] == 'VALID' for w_ in walls), 'not_valid': sum(w_['status'] != 'VALID' for w_ in walls),
                      'incorrect_total': sum(w_.get('n_incorrect', 0) for w_ in walls), 'timeouts_total': sum(w_.get('n_timeout', 0) for w_ in walls)}
    res['utc'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    res['analysis_code_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    res['freeze_sha256'] = hashlib.sha256(FZP.read_bytes()).hexdigest()
    res['tags'] = tag({})
    (OUT / 'ANALYSIS.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
    return res


if __name__ == '__main__':
    r = analyse()
    print(json.dumps({k: v for k, v in r.items() if k not in ('R10_write_tolerance_sensitivity',)}, indent=1, default=str)[:12000])
