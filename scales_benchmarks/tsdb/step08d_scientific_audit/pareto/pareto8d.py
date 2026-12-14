"""Step 8D Task F - Pareto case study and revised tolerance sensitivity (offline; historical Step 8 Pareto files untouched).

    python pareto8d.py -> PARETO_CASE_STUDY.csv, PARETO_SENSITIVITY_REVISED.csv, EPS_DOMINANCE_CYCLES.csv
Reuses step08 pareto8.scenario_data() (same objectives, same historical eps vector) and pareto8.eps_dom (unchanged rule).
Sensitivity scales the historical eps vector by k in {0, 0.5, 1, 1.5, 2} and restricts tolerance to subsets of objectives. It is a
retrospective description of how the tolerance-aware diagnostic depends on eps; it does NOT select a threshold.
An empty tolerance-aware frontier (possible: eps-dominance can be cyclic) is reported as EMPTY_FRONTIER, never as a retention value.
"""
from __future__ import annotations

import csv
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
REPO = TS.parents[1]
sys.path.insert(0, str(TS / 'step08_final_analysis/pareto_analysis'))
import pareto8 as P8  # noqa: E402

OBJ = P8.OBJ
CASE = ['H_4c07db3d50ba', 'H_b232019d3428', 'H_4829284e27af']


def wcsv(name, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def strict_dom(a, b):
    return all(a[o] <= b[o] for o in OBJ) and any(a[o] < b[o] for o in OBJ)


def eps_front(sp, eps):
    return sorted(v for v in sp if not any(P8.eps_dom(sp[u], sp[v], eps) for u in sp if u != v))


def cycles(sp, eps):
    ids = sorted(sp); d = {(a, b): P8.eps_dom(sp[a], sp[b], eps) for a in ids for b in ids if a != b}
    two = [(a, b) for a, b in itertools.combinations(ids, 2) if d[(a, b)] and d[(b, a)]]
    three = [c for c in itertools.combinations(ids, 3) for p in (c, (c[0], c[2], c[1])) if d[(p[0], p[1])] and d[(p[1], p[2])] and d[(p[2], p[0])]]
    return two, three


def main():
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    vid = {v['label']: v['v3_deployment_id'] for v in v3['variants'] if v['kind'] == 'cover'}
    case, sens, cyc = [], [], []
    for sc in P8.scenario_data():
        sp, hb, eps = sc['space'], sc['hbench'], sc['eps']
        if sc['benchmark'] == 'tsbs':
            ref = sp[CASE[0]]
            for d in CASE:
                x = sp[d]
                row = {'scenario': sc['key'], 'scale': sc['scale'], 'deployment': d, 'v3_tables': vid[d].replace('V3TSBS_', '').replace('+', ' + '),
                       'in_hbench': d in hb, 'hbench_rank': hb.index(d) + 1 if d in hb else 'NA', 'read_ms': x['read'], 'storage_live_bytes_3rep': x['storage'],
                       'load_seconds': x['write'], **{f'{o}_rel_vs_H_4c07db3d50ba': x[o] / ref[o] - 1 for o in OBJ},
                       'eps_read': eps['read'], 'eps_storage': eps['storage'], 'eps_write': eps['write'],
                       'strictly_dominated_by': ';'.join(u for u in sp if u != d and strict_dom(sp[u], x)) or 'none',
                       'eps_dominated_by': ';'.join(u for u in sp if u != d and P8.eps_dom(sp[u], x, eps)) or 'none',
                       'strictly_dominated_by_case_members': ';'.join(u for u in CASE if u != d and strict_dom(sp[u], x)) or 'none'}
                case.append(row)
        variants = {'all_objectives': eps, 'read_tolerance_only': {'read': eps['read'], 'storage': 0.0, 'write': 0.0},
                    'read_and_storage_tolerance': {'read': eps['read'], 'storage': eps['storage'], 'write': 0.0}}
        for vname, base in variants.items():
            if None in base.values():
                continue
            for k in (0.0, 0.5, 1.0, 1.5, 2.0):
                e = {o: base[o] * k for o in OBJ}; f = eps_front(sp, e); two, three = cycles(sp, e)
                sens.append({'scenario': sc['key'], 'scale': sc['scale'], 'tolerance_variant': vname, 'eps_multiplier_k': k,
                             'eps_read': e['read'], 'eps_storage': e['storage'], 'eps_write': e['write'], 'frontier_size': len(f),
                             'frontier': ';'.join(f) or 'EMPTY_FRONTIER', 'hbench_on_frontier': len(set(f) & set(hb)),
                             'retention': len(set(f) & set(hb)) / len(f) if f else 'EMPTY_FRONTIER', 'reciprocal_pairs': len(two), 'three_cycles': len(three),
                             'is_historical_setting': vname == 'all_objectives' and k == 1.0,
                             'label': 'RETROSPECTIVE SENSITIVITY (k=0 reproduces strict Pareto; k=1 reproduces the Step 8 diagnostic)'})
                if three:
                    cyc.append({'scenario': sc['key'], 'scale': sc['scale'], 'tolerance_variant': vname, 'k': k, 'example_cycle': ' -> '.join(three[0]), 'n_three_cycles': len(three)})
    wcsv('PARETO_CASE_STUDY.csv', case); wcsv('PARETO_SENSITIVITY_REVISED.csv', sens)
    wcsv('EPS_DOMINANCE_CYCLES.csv', cyc or [{'scenario': 'none', 'scale': '', 'tolerance_variant': '', 'k': '', 'example_cycle': 'no 3-cycle in any scenario/setting', 'n_three_cycles': 0}])
    hist = [r for r in sens if r['is_historical_setting']]
    print('PARETO8D', [(r['scenario'], r['scale'], r['frontier_size'], r['retention']) for r in hist], 'cycles:', len(cyc),
          'empty:', sum(r['frontier'] == 'EMPTY_FRONTIER' for r in sens))


if __name__ == '__main__':
    main()
