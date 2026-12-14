"""FASE A3 live check of the deadline path on the real cluster (not a measurement): a full-roster query under a tiny
deadline must end as `timeout`, submit nothing after the deadline, and drain (client in-flight, server ReadStage) off the clock.
    python live_check10.py --scale S1 --tag d10a01  -> manifests/LIVE_DEADLINE_CHECK.json"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run10 as R
import deadline10 as D
import oracle10 as O
import lib10 as L
a = argparse.ArgumentParser(); a.add_argument('--scale'); a.add_argument('--tag'); a = a.parse_args()
R.setup(R.S10 / 'runs' / 'live_check')
from cassandra.cluster import Cluster
orc = R.S10 / f'oracle_{a.scale}'
inst = {i['instance_key']: i for i in json.loads((orc / 'BOUND_INSTANCES.json').read_text())}
meta = O.meta_from_json(O.load_gz(orc / 'META.json.gz')); exp = O.load_gz(orc / 'EXPECTED.json.gz')
deps, plans, _ = R.design(); vm = {v['label']: v for v in R.variants()}
cl = Cluster(['127.0.0.1'], port=9042); names = R.ks_names(a.tag); out = {'utc': L.now(), 'checks': []}
for label, key, T in (('B_tsbs_series_bigint', 'N_Q15_R000', 0.25), ('H_4c07db3d50ba', 'N_Q12_R000', 0.25), ('H_b232019d3428', 'N_Q14_R000', 60.0)):
    s = D.DLSession(cl.connect(names[label]), names[label]); base = vm[label]['kind'] == 'baseline'
    calls = []; orig = s.session.execute_async
    def spy(*x, **k):
        calls.append(time.monotonic()); return orig(*x, **k)
    s.session.execute_async = spy
    t0 = time.monotonic()
    r = D.timed_query(s, deps.get(vm[label]['deployment_id']), inst[key], plans, meta, 600, base, T, R.bind_read_requests, R.execute_mock_rows)
    dl = t0 + T
    dr = D.drain(s.session, R.readstage_idle)
    ok = None
    if r['status'] == 'completed':
        from methodology.tsbs.stage9.benchmark import compare_values
        try:
            compare_values(exp[key], r['result'], rel_tol=1e-9, abs_tol=1e-8); ok = True
        except AssertionError:
            ok = False
    out['checks'].append({'variant': label, 'instance': key, 'deadline_s': T, 'status': r['status'], 'elapsed_s': round(r['elapsed_s'], 4),
                          'capped_s': r['capped_s'], 'statements': r['cql_statements'], 'pages': r['pages'],
                          'submissions_after_deadline': sum(1 for c in calls if c >= dl), 'submissions': len(calls),
                          'drain': dr, 'oracle_ok': ok, 'error': r['error']})
cl.shutdown()
L.jdump(R.S10 / 'manifests/LIVE_DEADLINE_CHECK.json', out); print(json.dumps(out['checks'], indent=1))
