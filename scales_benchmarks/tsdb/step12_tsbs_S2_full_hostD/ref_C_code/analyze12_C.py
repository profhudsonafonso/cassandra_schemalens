"""FASE C3 (machine C): TSBS-DL-1.1 S3 analysis, full universe (26 variants, viable space 24), both cohorts.

Implements the frozen rules of PROTOCOL_TSBS_DL_1_1_FREEZE.json verbatim (written after the freeze, before any Step 12
measurement result was seen; hash recorded in ANALYSIS.json):
  * metrics: metrics10 (frozen; QCR/TR/ER/IR/CML, uniform class weights, per-repetition, t intervals);
  * R4 order over the 24-variant viable space (B and H1-AA excluded); paired bootstrap over the 5 repetitions (frozen
    metrics10.rep_bootstrap, B = 2000); A/A floor = H1 vs H1-AA in this campaign; tie = metrics10.verdict == TIE;
  * R9: regret (primary; QCR difference reported), secondary regret restricted to classes with no censoring in any variant,
    Ibest, Ibest(A/A), Inear (5 %, same rounded QCR), rank-1-tied, top-3;
  * R10: strict front (method_eval.measured_pareto) and epsilon front (Step 8 eps_dom), objectives CML per cohort, live
    storage bytes, calibrated load time (load s / Raw load s on the same loader machine, D17); 2-objective sensitivity;
    eps = (A/A floor, 0.02, 0.0496);
  * censoring per class; D16: natural cohort of the 8 Step 10 variants, Step 12 vs Step 10 (unpaired bootstrap over
    repetitions, seed 20261212, same verdict rule with the Step 10 S3 A/A floor).
Every table carries protocol_version, machine_id, cohort_scope, deviation_ids, source_campaign.
    python analyze12_C.py [--run S3_full]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TS = HERE.parent
S10C = TS / 'step10_tsbs_S3_hostC'
sys.path.insert(0, str(S10C / 'code'))
sys.path.insert(0, str(TS.parents[1] / 'methodology/protocolo_v1'))
import metrics10 as MX  # noqa: E402
import method_eval as ME  # noqa: E402

FZ = json.loads((TS / 'step12_tsbs_S3_preload_bundle/PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_text())
AL = {v['alias']: v['label'] for v in FZ['universe']['variants']}
INV = {v: k for k, v in AL.items()}
VIABLE = [v['alias'] for v in FZ['universe']['variants'] if v['in_viable_space']]
HB = [INV[l] for l in FZ['universe']['hbench']['members_in_selector_order']]
STEP10_AL = ['H1', 'H2', 'H3', 'H4', 'H5', 'Raw', 'B', 'H1-AA']
EPS_W = 0.049597024178549276          # Step 8 TSBS S1 eps_write (exp(p95|ln t1/t2|) - 1), freeze R10
EPS_S = 0.02
OUT = HERE
T = float(FZ['deadline_s'])
DEV = FZ['s3']['deviation_ids']
OBJ3 = ('read', 'storage', 'write'); OBJ2 = ('read', 'storage')


def tag(d, campaign='step12', scope='natural+aligned'):
    return {'protocol_version': FZ['protocol_version'], 'machine_id': 'C', 'cohort_scope': scope, 'deviation_ids': DEV,
            'source_campaign': campaign, 'scale': 'S3', 'deadline_s': T, **d}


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
            r['elapsed_s'] = float(r['elapsed_s']); out.append(r)
    return out


def jl(p, d=None):
    try:
        return json.loads(Path(p).read_text())
    except Exception:  # noqa: BLE001
        return d


# ------------------------------------------------------------------ load-time objective (D17)
def load_times():
    """{alias: {'machine', 'load_seconds', 'raw_seconds', 'calibrated', 'source'}}; missing loaders -> calibrated None."""
    res = {}
    raw = {'C': 1356.78}                                             # Step 10 C Raw (decision S12C-RAW-D17)
    s10 = jl(S10C / 'load_S3/LOAD.json', {})
    for ks, r in (s10.get('keyspaces') or {}).items():
        a = INV.get(r.get('label'))
        if a:
            res[a] = {'machine': 'C', 'load_seconds': r['load_seconds'], 'source': 'step10 C load_S3/LOAD.json'}
    if 'Raw' in res:
        raw['C'] = res['Raw']['load_seconds']
    for l, r in (jl(HERE / 'LOAD_TIMES.json', {}) or {}).get('variants', {}).items():
        if r.get('status') == 'LOADED_VALIDATED':
            res[INV[l]] = {'machine': 'C', 'load_seconds': r['load_seconds'], 'source': 'step12 C LOAD_TIMES.json'}
    imps = (jl(HERE / 'IMPORTS.json', {}) or {}).get('variants', {})
    extra = {}                                                       # B/D LOAD_TIMES.json received later (B->C / D->C)
    for p in list(HERE.glob('inputs/LOAD_TIMES_*.json')):
        d = jl(p, {}); m = d.get('machine_id')
        if m:
            extra[m] = d
            rr = (d.get('variants') or {}).get(AL['Raw'], {})
            if rr.get('load_seconds'):
                raw[m] = rr['load_seconds']
    for l, r in imps.items():
        a = INV[l]
        if a in res or r.get('status') != 'IMPORTED_VALIDATED':
            continue
        att = r['attempts'][-1]; m = att.get('loader_machine')
        ls = None; src = None
        for j in (att.get('package_json') or {}).values():
            v = (j.get('load_validation') or {}).get('load_seconds')
            if v:
                ls, src = v, f'{m} package manifest'
        if m in extra and (extra[m].get('variants') or {}).get(l, {}).get('load_seconds'):
            ls, src = extra[m]['variants'][l]['load_seconds'], f'{m} LOAD_TIMES.json'
        res[a] = {'machine': m, 'load_seconds': ls, 'source': src}
    for a, r in res.items():
        rs = raw.get(r['machine'])
        r['raw_seconds'] = rs
        r['calibrated'] = (r['load_seconds'] / rs) if (rs and r['load_seconds']) else None
    return res, raw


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


# ------------------------------------------------------------------ main analysis
def analyse(run):
    run_dir = HERE / 'runs' / run; man = json.loads((run_dir / 'RUN.json').read_text())
    rows = rows_of(run_dir / 'raw_records.csv'); out = OUT / 'analysis'; res = {'run': run, 'utc': None}
    cohorts = [c for c in ('natural', 'aligned') if any(r['cohort'] == c for r in rows)]
    present = sorted({r['alias'] for r in rows})
    # ---- class table
    by = defaultdict(list)
    for r in rows:
        by[(r['alias'], r['cohort'], r['query_class'])].append(r)
    cls = []
    for (a, c, q), rs in sorted(by.items()):
        m = MX.cell(rs, T)
        cls.append(tag({'cohort': c, 'query_class': q, 'template': q[1:], 'variant': AL[a], 'alias': a,
                        **{k: r6(v) for k, v in m.items() if k != 'counts'}, 'counts': json.dumps(m['counts'], sort_keys=True)}))
    wcsv(out / 'CLASS_TABLE.csv', cls)
    # ---- censoring per class
    cen = []
    for c in cohorts:
        for q in sorted({r['query_class'] for r in rows if r['cohort'] == c}):
            trs = {a: next(x['TR'] for x in cls if x['cohort'] == c and x['query_class'] == q and x['alias'] == a) for a in present
                   if any(x['cohort'] == c and x['query_class'] == q and x['alias'] == a for x in cls)}
            via = {a: v for a, v in trs.items() if a in VIABLE}
            cen.append(tag({'cohort': c, 'query_class': q, 'variants': len(trs), 'variants_with_censoring': sum(1 for v in trs.values() if v > 0),
                            'variants_fully_censored': sum(1 for v in trs.values() if v >= 100), 'TR_min': r6(min(trs.values())),
                            'TR_max': r6(max(trs.values())), 'TR_mean': r6(float(np.mean(list(trs.values())))),
                            'viable_with_censoring': sum(1 for v in via.values() if v > 0),
                            'censoring_class': ('none' if max(trs.values()) == 0 else 'full_all_variants' if min(trs.values()) >= 100
                                                else 'partial'),
                            'uncensored_in_every_variant': max(trs.values()) == 0}))
    wcsv(out / 'CENSORING_BY_CLASS.csv', cen)
    # ---- aggregate per cohort
    agg, perrep = [], {}
    for c in cohorts:
        for a in AL:
            rs = [r for r in rows if r['cohort'] == c and r['alias'] == a]
            if not rs:
                continue
            u = MX.uniform(rs); pooled = MX.cell(rs, T); pr = MX.per_rep(rs); perrep[(c, a)] = pr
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
    wcsv(out / 'AGGREGATE.csv', agg)
    A = {(x['cohort'], x['alias']): x for x in agg}
    # ---- R4 / R9 per cohort
    con, rank, r9 = [], [], {}
    for c in cohorts:
        met = {a: {rep: v['CML_u_s'] for rep, v in perrep[(c, a)].items()} for a in AL if (c, a) in perrep}
        boot = MX.rep_bootstrap(met, list(met))
        fl = MX.aa_floor(boot, 'H1', 'H1-AA')
        summ = {a: {'QCR_u': A[(c, a)]['QCR_u'], 'CML_u_s': A[(c, a)]['CML_u_s']} for a in VIABLE if (c, a) in A}
        order = MX.r4_order(summ); best = order[0]
        vs_best = {}
        for a in order[1:]:
            rr = MX.ratio(boot, a, best); vs_best[a] = (rr, MX.verdict(rr, fl['abs_ln']))
        tie = sorted({best} | {a for a, (_, v) in vs_best.items() if v == 'TIE'})
        hb_order = [a for a in order if a in HB]; bhb = hb_order[0]
        cml = lambda a: summ[a]['CML_u_s']  # noqa: E731
        q1 = lambda a: round(summ[a]['QCR_u'], 1)  # noqa: E731
        regret = cml(bhb) / cml(best) - 1
        # secondary regret: classes without censoring in any variant (all 26 measured variants)
        unc = [x['query_class'] for x in cen if x['cohort'] == c and x['uncensored_in_every_variant']]
        sec = None
        if unc:
            s2 = {}
            for a in VIABLE:
                rs = [r for r in rows if r['cohort'] == c and r['alias'] == a and r['query_class'] in unc]
                if rs:
                    s2[a] = MX.uniform(rs)
            o2 = MX.r4_order(s2); b2 = o2[0]; h2 = [a for a in o2 if a in HB][0]
            sec = {'classes': unc, 'n_classes': len(unc), 'best': b2, 'best_hbench_member': h2,
                   'regret': s2[h2]['CML_u_s'] / s2[b2]['CML_u_s'] - 1, 'QCR_diff_pp': s2[h2]['QCR_u'] - s2[b2]['QCR_u'],
                   'order': o2, 'CML_u_s': {a: s2[a]['CML_u_s'] for a in o2}}
        r9[c] = {'aa_floor_pct': fl['pct'], 'aa_floor_abs_ln': fl['abs_ln'], 'r4_order_viable': order, 'best': best,
                 'best_label': AL[best], 'best_CML_u_s': cml(best), 'best_QCR_u': summ[best]['QCR_u'], 'tie_set_with_best': tie,
                 'best_hbench_member_R4': bhb, 'regret_primary': regret, 'regret_primary_pct': 100 * regret,
                 'regret_QCR_diff_pp': summ[bhb]['QCR_u'] - summ[best]['QCR_u'],
                 'Ibest': best in HB, 'Ibest_AA': bool(set(HB) & set(tie)),
                 'Inear': any(q1(h) == q1(best) and cml(h) <= 1.05 * cml(best) for h in HB if h in summ),
                 'rank1_tied': HB[0] in tie, 'top3': best in HB[:3] or bool(set(HB[:3]) & set(tie)),
                 'regret_secondary': sec, 'hbench_ranks_in_universe': {h: order.index(h) + 1 for h in HB if h in order}}
        for i, a in enumerate(order, 1):
            rr, v = vs_best.get(a, (None, 'BEST'))
            rank.append(tag({'cohort': c, 'rank_R4': i, 'alias': a, 'variant': AL[a], 'hbench_rank': HB.index(a) + 1 if a in HB else None,
                             'QCR_u': summ[a]['QCR_u'], 'CML_u_s': summ[a]['CML_u_s'], 'CML_ratio_vs_best': r6(rr and rr['ratio']),
                             'ci95_lo': r6(rr and rr['ci_lo']), 'ci95_hi': r6(rr and rr['ci_hi']), 'verdict_vs_best': v,
                             'in_tie_set': a in tie, 'QCR_diff_vs_best_pp': r6(summ[a]['QCR_u'] - summ[best]['QCR_u'])}))
        pairs = [(h, 'B') for h in HB] + [(h, 'Raw') for h in HB] + [('H1', 'H1-AA')] + [(a, best) for a in order if a != best]
        for a, b in pairs:
            if a in met and b in met:
                rr = MX.ratio(boot, a, b)
                con.append(tag({'cohort': c, 'a': a, 'b': b, 'role': 'aa_control' if b == 'H1-AA' else ('vs_best' if b == best else f'vs_{b}'),
                                'CML_ratio': r6(rr['ratio']), 'ci95_lo': r6(rr['ci_lo']), 'ci95_hi': r6(rr['ci_hi']),
                                'aa_floor_pct': r6(fl['pct']), 'verdict': MX.verdict(rr, fl['abs_ln']),
                                'QCR_diff_pp': r6(A[(c, a)]['QCR_u'] - A[(c, b)]['QCR_u'])}))
    wcsv(out / 'RANKING_R4.csv', rank); wcsv(out / 'CONTRASTS.csv', con)
    res['R9'] = r9
    # ---- R10 Pareto
    lt, raw = load_times(); sto = (jl(HERE / 'STORAGE_S3.json', {}) or {}).get('variants', {})
    obj_rows, par = [], {}
    for c in cohorts:
        sp = {}
        for a in VIABLE:
            st = sto.get(AL[a], {}).get('live_bytes'); w = lt.get(a, {}).get('calibrated'); rd = A.get((c, a), {}).get('CML_u_s')
            sp[a] = {'read': rd, 'storage': st, 'write': w}
            obj_rows.append(tag({'cohort': c, 'alias': a, 'variant': AL[a], 'in_hbench': a in HB, 'read_CML_u_s': rd, 'storage_live_bytes': st,
                                 'write_calibrated': r6(w), 'load_seconds': lt.get(a, {}).get('load_seconds'), 'loader_machine': lt.get(a, {}).get('machine'),
                                 'raw_seconds_same_loader': lt.get(a, {}).get('raw_seconds'), 'load_source': lt.get(a, {}).get('source'),
                                 'storage_source': sto.get(AL[a], {}).get('source')}))
        eps = {'read': r9[c]['aa_floor_pct'] / 100, 'storage': EPS_S, 'write': EPS_W}
        ok2 = all(v['read'] is not None and v['storage'] is not None for v in sp.values())
        ok3 = ok2 and all(v['write'] is not None for v in sp.values())
        par[c] = {'three_objectives': pareto(sp, OBJ3, eps) if ok3 else {'status': 'PENDING: calibrated load time missing for ' +
                                                                       ','.join(a for a, v in sp.items() if v['write'] is None)},
                  'two_objectives_sensitivity': pareto(sp, OBJ2, eps) if ok2 else {'status': 'PENDING: storage missing'}}
    wcsv(out / 'PARETO_OBJECTIVES.csv', obj_rows)
    res['R10'] = par; res['load_time_calibration'] = {'raw_seconds_by_loader': raw, 'eps_write': EPS_W, 'eps_storage': EPS_S}
    # ---- D16: natural cohort, the 8 Step 10 variants, Step 12 vs Step 10
    d16 = None
    p10 = S10C / 'runs/S3_C/raw_records.csv'
    if 'natural' in cohorts and p10.exists():
        rows10 = [r for r in rows_of(p10) if r['cohort'] == 'natural']
        rows12 = [r for r in rows if r['cohort'] == 'natural' and r['alias'] in STEP10_AL]
        fl10 = jl(S10C / 'runs/S3_C/analysis/ANALYSIS.json', {}).get('aa_floor_pct', {}).get('natural')
        fl10_ln = math.log(1 + fl10 / 100) if fl10 else None
        rng = np.random.default_rng(20261212)
        tab = []; s10s, s12s = {}, {}
        for a in STEP10_AL:
            pr10 = MX.per_rep([r for r in rows10 if r['alias'] == a]); pr12 = MX.per_rep([r for r in rows12 if r['alias'] == a])
            v10 = np.array([v['CML_u_s'] for v in pr10.values()]); v12 = np.array([v['CML_u_s'] for v in pr12.values()])
            u10 = MX.uniform([r for r in rows10 if r['alias'] == a]); u12 = MX.uniform([r for r in rows12 if r['alias'] == a])
            s10s[a] = u10; s12s[a] = u12
            b12 = v12[rng.integers(0, len(v12), size=(2000, len(v12)))].mean(axis=1)
            b10 = v10[rng.integers(0, len(v10), size=(2000, len(v10)))].mean(axis=1)
            rat = b12 / b10; lo, hi = np.quantile(rat, [0.025, 0.975]); pt = u12['CML_u_s'] / u10['CML_u_s']
            rr = {'ratio': pt, 'ci_lo': float(lo), 'ci_hi': float(hi), 'ln_ratio': math.log(pt)}
            tab.append(tag({'cohort': 'natural', 'alias': a, 'variant': AL[a], 'CML_u_s_step10': r6(u10['CML_u_s']), 'CML_u_s_step12': r6(u12['CML_u_s']),
                            'ratio_12_over_10': r6(pt), 'ci95_lo': r6(float(lo)), 'ci95_hi': r6(float(hi)),
                            'QCR_u_step10': r6(u10['QCR_u']), 'QCR_u_step12': r6(u12['QCR_u']), 'QCR_diff_pp': r6(u12['QCR_u'] - u10['QCR_u']),
                            'TR_u_step10': r6(u10['TR_u']), 'TR_u_step12': r6(u12['TR_u']),
                            'verdict_step10_floor': MX.verdict(rr, fl10_ln) if fl10_ln else None}, campaign='step10+step12', scope='natural'))
        ranked = [a for a in STEP10_AL if a not in ('H1-AA',)]
        o10 = MX.r4_order({a: s10s[a] for a in ranked}); o12 = MX.r4_order({a: s12s[a] for a in ranked})
        d16 = {'aa_floor_step10_natural_pct': fl10, 'r4_order_step10': o10, 'r4_order_step12_same_subset': o12,
               'kendall_tau': MX.kendall_tau(o10, o12), 'same_best': o10[0] == o12[0],
               'variants_within_step10_floor': sum(1 for x in tab if x['verdict_step10_floor'] == 'TIE'),
               'n_variants': len(tab), 'method': 'unpaired bootstrap over repetitions (independent resampling of the 5 repetition means, B = 2000, seed 20261212); TIE iff CI contains 1 or |ln ratio| < Step 10 S3 natural A/A floor'}
        wcsv(out / 'D16_NATURAL_STEP10_VS_STEP12.csv', tab)
    res['D16'] = d16
    # ---- windows
    walls = []
    for rep, x in man['repetitions'].items():
        for att in x['attempts']:
            walls.append(tag({'rep': int(rep), 'attempt': att['attempt'], 'status': att['status'], **att['timers_s'],
                              **{f'n_{k}': v for k, v in (att.get('status_counts') or {}).items()},
                              'guard_passed': (att.get('isolation_guard') or {}).get('passed'),
                              'infra_passed': (att.get('infrastructure') or {}).get('passed')}))
    wcsv(out / 'WINDOWS.csv', walls)
    res['windows'] = {'valid': sum(1 for w in walls if w['status'] == 'VALID'), 'discarded': sum(1 for w in walls if w['status'] != 'VALID'),
                      'incorrect_total': sum(att.get('incorrect_total', 0) for x in man['repetitions'].values() for att in x['attempts'] if att['status'] == 'VALID')}
    from datetime import datetime, timezone
    res['utc'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    res['analysis_code_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    res['freeze_sha256'] = hashlib.sha256((TS / 'step12_tsbs_S3_preload_bundle/PROTOCOL_TSBS_DL_1_1_FREEZE.json').read_bytes()).hexdigest()
    res['tags'] = tag({})
    (out / 'ANALYSIS.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--run', default='S3_full')
    x = ap.parse_args()
    r = analyse(x.run)
    print(json.dumps({c: {k: r['R9'][c][k] for k in ('best', 'best_hbench_member_R4', 'regret_primary_pct', 'Ibest', 'Ibest_AA', 'Inear', 'rank1_tied', 'top3')} for c in r['R9']}, indent=1))
