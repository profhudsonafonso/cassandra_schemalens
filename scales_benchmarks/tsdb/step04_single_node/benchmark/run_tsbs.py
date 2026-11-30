"""Step 4 TSBS harness: the frozen V2 protocol-v1 harness (tsbs/v2_protocolo_v1/tsbs_v1/measure.py, unchanged on disk)
driven by a Step 4 registration. In-memory substitutions (all declared):
  * dataset: S0-NESTED (first 40 hosts of the official S3 master) or S0-HISTORICAL (population-sensitivity run);
  * instances: the frozen 96 instance keys, with all-host rosters bound to the current dataset inventory;
  * routes: frozen V3 per-instance routes (as in the V3 campaign), no route redesign;
  * consistency LOCAL_QUORUM on the default execution profile; disk gate before every load and repetition;
  * physical storage (du, commitlog, compactionstats) captured at the same instant as tablestats.
The oracle is recomputed by the harness from the loaded dataset (never reused from the other population).

    python run_tsbs.py --population nested|historical --out DIR
"""
from __future__ import annotations

import argparse
import importlib
import json
import subprocess
import sys
from pathlib import Path

STEP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402
from tsbs_instances import bind_instances  # noqa: E402

TS = C.REPO / 'tsbs/v2_protocolo_v1'


def run(population, out):
    fz = C.read(STEP / 'manifests/PROTOCOL_FREEZE.json')
    key = 'tsbs_nested' if population == 'nested' else 'tsbs_historical_comparison'
    cfg = fz[key]
    for p in (TS / 'frozen_design', C.PROTOCOL_DIR, TS / 'tsbs_v1'):
        sys.path.insert(0, str(p))
    CP = importlib.import_module('common_paths'); M = importlib.import_module('measure'); F2 = importlib.import_module('freeze')
    from methodology.tsbs.stage9.dataset import load_cpu_dataset
    if population == 'nested':
        man = C.read(STEP / 'recovery/TSBS_MASTER_MANIFEST.json')
        data = C.REPO / man['subsets']['S0-N']['double_path']; label = 'S0-NESTED'
    else:
        data = TS / 'data/tsbs_cpu_only_cassandra_double.txt.gz'; label = 'S0-HISTORICAL'
    ds = load_cpu_dataset(data, max_observations=50000)
    v3 = C.read(C.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json')
    variants = v3['variants'] if population == 'nested' else [v for v in v3['variants'] if v['label'] in cfg['predeclared_variants']]
    inst, rep = bind_instances(C.read(TS / 'data/query_instances.json'), ds['hostnames'])
    if out.exists():
        raise SystemExit(f'{out} exists; Step 4 outputs are never overwritten')
    out.parent.mkdir(parents=True, exist_ok=True)
    inst_path = out.parent / f'{out.name}_BOUND_INSTANCES.json'
    inst_path.write_text(json.dumps(inst, indent=1) + '\n')
    v2 = C.read(TS / 'PREREGISTRATION_TSBS_V1.json')
    hreg = {**{k: v2[k] for k in ('interval_s', 'decision_metric', 'benchmark')},
            'status': f'STEP4_HARNESS_REGISTRATION ({label}; from manifests/PROTOCOL_FREEZE.json)', 'population': label,
            'data': {'path': str(data), 'sha256': C.S2.sha(data)}, 'instances': {'path': str(inst_path), 'sha256': C.S2.sha(inst_path), 'binding': rep},
            'variants': variants, 'aa_pairs': v3['aa_pairs'], 'container': cfg['container'], 'port': cfg['port'], 'run_tag': cfg['run_tag'],
            'warmup': fz['tsbs_nested']['warmup'], 'rounds': fz['tsbs_nested']['rounds'], 'measurement_seed_base': cfg['measurement_seed_base'],
            'code_sha256': CP.code_hashes(), 'design_phase': {'frozen_sha256': CP.frozen_hashes()}, 'consistency': C.CONSISTENCY}
    reg_path = out.parent / f'{out.name}_HARNESS_REGISTRATION.json'
    with reg_path.open('x') as f:
        json.dump(hreg, f, indent=2, sort_keys=True, default=str)
    F2.dataset = lambda: ds                                   # loaded population (S0-NESTED or S0-HISTORICAL)
    orig_design = F2.design_objects

    def design_objects():
        _d, plans, writes = orig_design()                     # validates the frozen design snapshot (V2 check)
        deps = {v['deployment_id']: {'deployment_id': v['deployment_id'], 'candidate_ids': v['candidates'], 'v3_routes': v['v3_routes']}
                for v in variants if v['kind'] in ('cover', 'aa_replica')}
        return deps, plans, writes
    F2.design_objects = design_objects
    orig_rq = M.run_query

    def run_query(sess, dep, i, plans, ds_, interval_s, baseline):
        if baseline:
            return orig_rq(sess, dep, i, plans, ds_, interval_s, baseline)
        from methodology.tsbs.stage5.runtime import bind_read_requests, execute_mock_rows
        pid = dep['v3_routes'][i['instance_key']]; plan = plans[pid]
        reqs = bind_read_requests(plan, **i['params'])
        return execute_mock_rows(plan, [(r, sess.fetch(r)) for r in reqs]), len(reqs), pid
    M.run_query = run_query
    orig_load = M.load_variant

    def load_variant(cluster, ks, v, deps, writes, ds_, status):
        C.disk_gate(200 * 1024 ** 2, out / 'disk_checks.jsonl', f'before load {ks}')
        return orig_load(cluster, ks, v, deps, writes, ds_, status)
    M.load_variant = load_variant
    M.PREREG = reg_path
    cl = C.set_consistency()
    (out.parent / f'{out.name}_storage').mkdir(exist_ok=True)   # measure.main creates `out` itself (exist_ok=False)
    C.patch_env(M.E, out.parent / f'{out.name}_storage', cfg['container'], 2 * 1024 ** 3, f'tsbs-{population}')
    C.dump(out.parent / f'{out.name}_CONSISTENCY.json', cl)
    sys.argv = ['measure.py', '--out', str(out)]
    try:
        M.main()
    finally:
        subprocess.run(['docker', 'stop', cfg['container']], capture_output=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--population', choices=['nested', 'historical'], required=True)
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    run(a.population, a.out.resolve())
