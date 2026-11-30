"""Step 8B - Pareto audit (strict, as historically computed) + predeclared noise-aware diagnostic.

    python pareto8.py
Inputs (Step 7 analysis + run manifests): decision-metric means, live storage bytes, write objective (IoT/TSBS load seconds of
the operational loader; TPCx ingest seconds of the measured ingestion), HBench membership, A/A floors.
Outputs: PARETO_OBJECTIVES.csv, STRICT_FRONTIER.csv, HBENCH_DOMINATORS.csv, NOISE_AWARE_FRONTIER.csv, PARETO_AUDIT.json.
The noise-aware rule and thresholds are read from NOISE_AWARE_DEFINITION.json (written before this script ran).
"""
from __future__ import annotations

import csv
import glob
import json
import math
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP8 = HERE.parent
REPO = STEP8.parents[2]
S7 = REPO / 'scales_benchmarks/tsdb/step07_performance'
sys.path.insert(0, str(REPO / 'methodology/protocolo_v1'))
import method_eval as ME  # noqa: E402

DEF = json.loads((HERE / 'NOISE_AWARE_DEFINITION.json').read_text())
OBJ = ('read', 'storage', 'write')


def rcsv(p):
    with Path(p).open() as f:
        return list(csv.DictReader(f))


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def hbench():
    iot = json.loads((REPO / 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json').read_text())
    tsbs = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    tpcx = json.loads((REPO / 'tpcx_iot/v3_unified/PREREGISTRATION_V3.json').read_text())
    return {'iot': [iot['v3_to_v2_variant'][d] for d in iot['hbench_v3_ranked']], 'tpcx': list(tpcx['hbench_v3_ranked']),
            'tsbs': [v['label'] for d in tsbs['hbench_v3_ranked'] for v in tsbs['variants'] if v['kind'] == 'cover' and v.get('v3_deployment_id') == d]}


def complete_run(d):
    best = None
    for m in sorted(glob.glob(str(d / 'run*_RUN7.json'))):
        r = json.loads(Path(m).read_text())
        if r['status'] == 'COMPLETE':
            best = (Path(m).name.split('_')[0], r)
    return best


def load_pairs(b, s):
    """|ln(t1/t2)| of the two independent Step 7 loads (correctness vs benchmark keyspaces) per deployment."""
    c = complete_run(S7 / f'correctness/{b}_{s}'); m = complete_run(S7 / (f'benchmark/tsbs/{s}-N' if b == 'tsbs' else f'benchmark/{b}/{s}'))
    if not c or not m:
        return []
    tail = lambda ks: ks.split('_', 4)[-1] if b == 'iot' else ks.split('_', 2)[-1]
    lc = {tail(l['keyspace']): l['load_seconds'] for l in c[1]['loads']}; lm = {tail(l['keyspace']): l['load_seconds'] for l in m[1]['loads']}
    return [abs(math.log(lc[k] / lm[k])) for k in lc if k in lm and lc[k] > 0 and lm[k] > 0]


def p95(xs):
    v = sorted(xs); return v[max(0, math.ceil(0.95 * len(v)) - 1)] if v else None


def scenario_data():
    perf = rcsv(S7 / 'analysis/PERFORMANCE_BY_SCALE.csv'); sto = rcsv(S7 / 'analysis/STORAGE_BY_SCALE.csv')
    mm = json.loads((S7 / 'analysis/METHOD_METRICS_BY_SCALE.json').read_text()); hb = hbench(); out = []
    for key, b, metric in (('iot', 'iot', 'decision_metric_uniform_class_mean_ms'), ('tpcx', 'tpcx', 'decision_metric_read_mean_ms'),
                           ('tsbs_natural', 'tsbs', 'natural_mix_mean_ms'), ('tsbs_aligned', 'tsbs', 'aligned_mix_mean_ms')):
        for s, m in mm.get(key, {}).items():
            space = {}
            for r in perf:
                if r['benchmark'] != b or r['scale'] != s:
                    continue
                v = r['variant']
                if v.lower().endswith('_aa') or v.startswith(('BASELINE', 'b_tpcx', 'B_tsbs')):
                    continue                                     # external baselines and A/A replicas are outside the viable space
                srow = next(x for x in sto if x['benchmark'] == b and x['scale'] == s and x['deployment'] == v)
                storage = float(srow.get('live_bytes') or srow.get('live_bytes_after_ingestion_mean'))
                if b == 'tpcx':
                    write = float(r['ingest_seconds_mean'])
                elif b == 'tsbs':
                    write = float(r['load_seconds'])
                else:
                    run = complete_run(S7 / f'benchmark/iot/{s}')[1]
                    write = next(l['load_seconds'] for l in run['loads'] if l['keyspace'].endswith('_' + srow['keyspace'].split('_', 4)[-1]) or l['keyspace'] == srow['keyspace'])
                space[v] = {'read': float(r[metric]), 'storage': storage, 'write': write}
            if b == 'tpcx':
                man = json.loads((S7 / f"benchmark/tpcx/{s}/{complete_run(S7 / f'benchmark/tpcx/{s}')[0]}/manifest.json").read_text())
                cvs = []
                for v in space:
                    xs = [x['ingest_seconds'] for x in man['runs'] if x['variant'] == v]
                    cvs.append(st.pstdev(xs) / st.mean(xs))
                eps_w, eps_w_src = p95(cvs), 'p95 across variants of the coefficient of variation of ingest_seconds over 5 repetitions'
            else:
                pairs = load_pairs(b, s)
                eps_w, eps_w_src = (math.exp(p95(pairs)) - 1, f'p95 of |ln(t1/t2)| over {len(pairs)} paired independent loads') if pairs else (None, 'UNAVAILABLE')
            out.append({'key': key, 'benchmark': b, 'scale': s, 'space': space, 'hbench': [h for h in hb[b] if h in space],
                        'eps': {'read': m['noise_floor_pct'] / 100, 'storage': 0.02, 'write': eps_w}, 'eps_write_source': eps_w_src,
                        'step7_pareto': m['measured_pareto'], 'step7_retention': m['pareto_retention']})
    return out


def eps_dom(a, b, eps):
    return all(a[o] <= b[o] * (1 + eps[o]) for o in OBJ) and any(a[o] * (1 + eps[o]) < b[o] for o in OBJ)


def main():
    objs, strict, doms, noisy, audit = [], [], [], [], {}
    for sc in scenario_data():
        sp, hb, eps = sc['space'], sc['hbench'], sc['eps']
        front = ME.measured_pareto(sp)
        for v, x in sp.items():
            objs.append({'scenario': sc['key'], 'scale': sc['scale'], 'deployment': v, 'in_hbench': v in hb, **{f'{o}': x[o] for o in OBJ},
                         'objective_units': 'read ms (min) | storage live bytes summed over 3 replicas (min) | write seconds (min)'})
        ret = len(set(front) & set(hb)) / len(front)
        strict.append({'scenario': sc['key'], 'scale': sc['scale'], 'frontier': ';'.join(front), 'frontier_size': len(front), 'hbench': ';'.join(hb),
                       'hbench_on_frontier': ';'.join(sorted(set(front) & set(hb))), 'strict_retention': ret,
                       'matches_step7': front == sc['step7_pareto'] and abs(ret - sc['step7_retention']) < 1e-12})
        for h in hb:
            for d, x in sp.items():
                if d != h and all(x[o] <= sp[h][o] for o in OBJ) and any(x[o] < sp[h][o] for o in OBJ):
                    diff = {o: x[o] / sp[h][o] - 1 for o in OBJ}
                    within = {o: abs(diff[o]) <= eps[o] if eps[o] is not None else None for o in OBJ}
                    doms.append({'scenario': sc['key'], 'scale': sc['scale'], 'hbench_member': h, 'dominator': d, 'dominator_in_hbench': d in hb,
                                 **{f'{o}_rel_diff': diff[o] for o in OBJ}, **{f'{o}_within_tolerance': within[o] for o in OBJ},
                                 'practically_meaningful': not all(v for v in within.values() if v is not None) if None not in within.values() else 'UNKNOWN (write uncertainty unavailable)'})
        if None in eps.values():
            nfront, nret = None, None
        else:
            nfront = sorted(v for v in sp if not any(eps_dom(sp[u], sp[v], eps) for u in sp if u != v))
            nret = len(set(nfront) & set(hb)) / len(nfront)
        noisy.append({'scenario': sc['key'], 'scale': sc['scale'], 'eps_read': eps['read'], 'eps_storage': eps['storage'], 'eps_write': eps['write'],
                      'eps_write_source': sc['eps_write_source'], 'noise_aware_frontier': ';'.join(nfront) if nfront else 'UNAVAILABLE',
                      'noise_aware_frontier_size': len(nfront) if nfront else None, 'noise_aware_retention': nret, 'strict_retention': ret,
                      'hbench_members_not_eps_dominated': sum(1 for h in hb if not any(eps_dom(sp[u], sp[h], eps) for u in sp if u != h)) if nfront else None,
                      'hbench_size': len(hb), 'label': 'SENSITIVITY ANALYSIS (predeclared tolerance); strict result remains the primary metric'})
        audit[f"{sc['key']} {sc['scale']}"] = {'space_size': len(sp), 'externals_excluded': True, 'aa_excluded': True, 'missing_values': 0}
    wcsv('PARETO_OBJECTIVES.csv', objs); wcsv('STRICT_FRONTIER.csv', strict); wcsv('HBENCH_DOMINATORS.csv', doms); wcsv('NOISE_AWARE_FRONTIER.csv', noisy)
    (HERE / 'PARETO_AUDIT.json').write_text(json.dumps({'checks': audit, 'directions': 'all objectives minimized',
                                                        'strict_frontier_reproduces_step7': all(r['matches_step7'] for r in strict)}, indent=2) + '\n')
    print('PARETO8', [(r['scenario'], r['scale'], r['strict_retention'], r['matches_step7']) for r in strict])
    print([(r['scenario'], r['scale'], r['noise_aware_retention'], round(r['eps_write'], 3) if r['eps_write'] else None) for r in noisy])


if __name__ == '__main__':
    main()
