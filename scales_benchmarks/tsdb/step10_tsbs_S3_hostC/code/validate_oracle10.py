"""FASE A1 - equivalence of the D8 batch oracle (oracle10) with the current frozen oracle (tsbs_v1/oracle.py) at S0, S1, S2.

    python validate_oracle10.py S0 S1 S2      -> manifests/ORACLE_EQUIVALENCE_<S>.json (+ ORACLE_EQUIVALENCE.json summary)
Instances: the 96 frozen instances bound to the scale inventory (both cohorts) + 320 seeded synthetic instances
(20 per template): unaligned windows (random second offsets), 1/8/64-host subsets and full rosters, every kind
(MAX per minute/hour, AVG per host-hour, usage_user > 90 predicate, last point, top-5 rollup).
Comparison: frozen compare_values (rel 1e-9, abs 1e-8) AND exact equality count.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402
import oracle10 as O  # noqa: E402

REPO = L.REPO
TSV = REPO / 'tsbs/v2_protocolo_v1'
for p in (TSV / 'frozen_design', TSV / 'tsbs_v1', REPO / 'scales_benchmarks/tsdb/step04_single_node'):
    sys.path.insert(0, str(p))
DATA = {s: REPO / f'scales_benchmarks_data/tsbs_nested/{s}-N/tsbs_cpu_only_cassandra_double.txt.gz' for s in ('S0', 'S1', 'S2')}
HOSTS = {'S0': 40, 'S1': 400, 'S2': 4000}


def synthetic(inventory, start, last, seed, per_template=20):
    rng = random.Random(seed); out = []
    span_end = last + 600 * 1_000_000_000
    for q in O.SPEC:
        for j in range(per_template):
            size = [1, 8, 64, len(inventory)][j % 4]; size = min(size, len(inventory))
            hosts = list(inventory) if size == len(inventory) else rng.sample(inventory, size)
            dur = rng.choice([3600, 12 * 3600, 8 * 3600, 1800, 24 * 3600]) * 1_000_000_000
            lo = start + rng.randrange(0, max(1, (span_end - start - dur) // 1_000_000_000)) * 1_000_000_000 + rng.randrange(0, 1_000_000_000)
            out.append({'instance_key': f'SYN_{q}_{j:03d}', 'query_id': q, 'cohort': 'synthetic',
                        'params': {'hostnames': hosts, 'start_ns': lo, 'end_ns': lo + dur, 'complete_host_roster': size == len(inventory)}})
    return out


def exact(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def validate(scale):
    from methodology.tsbs.stage9.dataset import load_cpu_dataset
    from methodology.tsbs.stage9.benchmark import compare_values
    from oracle import Oracle
    from tsbs_instances import bind_instances
    t0 = time.time()
    ds = load_cpu_dataset(DATA[scale], max_observations=HOSTS[scale] * 216 + 1)
    frozen_inst = json.loads((TSV / 'data/query_instances.json').read_text())
    bound, rep = bind_instances(frozen_inst, ds['hostnames'])
    inv = sorted(ds['hostnames'], key=lambda h: int(h.split('_')[1]))
    insts = bound + synthetic(inv, ds['start_ns'], ds['last_ns'], seed=20261204 + HOSTS[scale])
    t_frozen0 = time.time(); orc = Oracle(ds['events']); ref = {i['instance_key']: orc.answer(i['query_id'], i['params']) for i in insts}
    t_frozen = time.time() - t_frozen0
    del orc
    t_new0 = time.time(); new, meta = O.precompute(DATA[scale], insts); t_new = time.time() - t_new0
    res = {'scale': scale, 'instances': len(insts), 'frozen_bound': len(bound), 'synthetic': len(insts) - len(bound), 'binding': rep,
           'tolerant_equal': 0, 'exact_equal': 0, 'mismatches': [], 'empty_answers': 0, 'rows_compared': 0}
    for i in insts:
        k = i['instance_key']
        try:
            compare_values(ref[k], new[k], rel_tol=1e-9, abs_tol=1e-8); res['tolerant_equal'] += 1
        except AssertionError as e:
            res['mismatches'].append({'instance': k, 'error': str(e)[:300]})
        res['exact_equal'] += exact(ref[k], new[k]); res['empty_answers'] += not ref[k]; res['rows_compared'] += len(ref[k])
    res['by_kind'] = {}
    for i in insts:
        kd = O.SPEC[i['query_id']][0]; d = res['by_kind'].setdefault(kd, {'n': 0, 'nonempty': 0})
        d['n'] += 1; d['nonempty'] += bool(ref[i['instance_key']])
    meta_check = {'start_ns_equal': meta['start_ns'] == ds['start_ns'], 'last_ns_equal': meta['last_ns'] == ds['last_ns'],
                  'hostnames_equal': sorted(meta['hostnames']) == sorted(ds['hostnames']), 'series_ids_equal': meta['series_ids'] == ds['series_ids'],
                  'observations_equal': meta['observations'] == ds['observations'], 'source_sha256_equal': meta['source_sha256'] == ds['source_sha256']}
    res.update({'meta_equivalence': meta_check, 'seconds_frozen_oracle': round(t_frozen, 1), 'seconds_batch_oracle': round(t_new, 1),
                'seconds_total': round(time.time() - t0, 1), 'equivalent': not res['mismatches'] and all(meta_check.values()),
                'data': str(DATA[scale].relative_to(REPO)), 'data_sha256': ds['source_sha256'], 'utc': L.now()})
    L.jdump(HERE.parent / f'manifests/ORACLE_EQUIVALENCE_{scale}.json', res)
    print(scale, 'equivalent', res['equivalent'], 'tolerant', res['tolerant_equal'], '/', len(insts), 'exact', res['exact_equal'],
          'rows', res['rows_compared'], meta_check, flush=True)
    return res


if __name__ == '__main__':
    allr = {s: validate(s) for s in sys.argv[1:]}
    summ = L.jload(HERE.parent / 'manifests/ORACLE_EQUIVALENCE.json', {})
    summ.update({s: {k: r[k] for k in ('equivalent', 'instances', 'tolerant_equal', 'exact_equal', 'rows_compared', 'seconds_batch_oracle')} for s, r in allr.items()})
    L.jdump(HERE.parent / 'manifests/ORACLE_EQUIVALENCE.json', summ)
    sys.exit(0 if all(r['equivalent'] for r in allr.values()) else 1)
