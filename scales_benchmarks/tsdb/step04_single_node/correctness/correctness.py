"""Step 4B - semantic correctness gates (one process per benchmark; frozen snapshots ship clashing packages).

    python correctness.py tpcx    # 10 frozen read routes x 120 probes, offline physical execution vs independent oracle
    python correctness.py tsbs    # V3 routes x 96 instances on S0-NESTED vs independent oracle (route guards checked)
    python correctness.py iot     # runs benchmark/run_iot.py correctness (live Cassandra 4.1.12, 229 instances x 6)
    python correctness.py gate    # QUERY_CORRECTNESS.csv, ORACLE_COMPARISON.json, UPSTREAM_FIDELITY_STATUS.json, CORRECTNESS_GATE.json

No workload, CandidateSpec, DDL or HBench is modified. Failing inputs/outputs are preserved under failures/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP = HERE.parent
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402

FIELDS = ['benchmark', 'dataset', 'deployment', 'v3_deployment_id', 'query_class', 'instance_id', 'expected_result_hash',
          'actual_result_hash', 'expected_rows', 'actual_rows', 'plan_id', 'semantic_validation_status', 'correctness_verdict', 'error', 'note']


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=repr).encode()).hexdigest()


def write_rows(name, rows):
    with (HERE / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore'); w.writeheader(); w.writerows(rows)


# ------------------------------------------------------------------------------------------------ TPCx
def tpcx():
    v2 = C.REPO / 'tpcx_iot/v2_protocolo_v1'
    for p in (v2 / 'tpcx_v1', v2 / 'frozen_design', C.PROTOCOL_DIR):
        sys.path.insert(0, str(p))
    import measure as M                                    # frozen V2 harness module (designs())
    from methodology.tpcx_iot.stage9.experiment import events
    from methodology.tpcx_iot.stage91.experiment import expected_rows_from_watermark, make_probe, schedule_by_step
    from methodology.tpcx_iot.stage5.runtime import bind_read_requests, merge_read_results
    from methodology.tpcx_iot.stage5.offline import physical_index, mock_cassandra_result
    W = dict(M.WORKLOAD)
    comp, reads, writes, ddl = M.designs()
    reg = C.read(v2 / 'PREREGISTRATION_TPCX_V1.json')
    deps = sorted({v['deployment_id'] for v in reg['variants']})
    jobs = schedule_by_step(seed_steps=W['seed_steps'], bench_steps=W['bench_steps'], reads=W['read_operations'])
    probes = [make_probe(W['seed_steps'] + i, j, sensors=W['sensors'], tick_ms=W['tick_ms']) for i, js in sorted(jobs.items()) for j in js]
    allev = events(stations=W['stations'], sensors=W['sensors'], steps=W['seed_steps'] + W['bench_steps'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
    base = allev[0]['event_ts']
    stations = [f'ST{x:03}' for x in range(W['stations'])]
    rows = []
    for d in deps:
        hd = comp[d]; plan = reads[hd['route']['Q_READ_2_WINDOWS']['candidate_id']]
        if d == M.BASELINE_ID:            # logical baseline plan has no physical partition_key: the Stage 5 offline executor
            for pr in probes:             # cannot run it (tool limitation, see tool_limitation_tpcx_baseline/); runtime check only
                exp = expected_rows_from_watermark(pr, stations=W['stations'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
                rows.append({'benchmark': 'tpcx', 'dataset': 'S0', 'deployment': d, 'v3_deployment_id': None, 'query_class': 'Q_READ_2_WINDOWS',
                             'instance_id': f"probe_{pr['logical_query_index']:03d}_step{pr['watermark_step']}", 'expected_result_hash': h(exp),
                             'expected_rows': len(exp), 'plan_id': plan['plan_id'],
                             'semantic_validation_status': 'RUNTIME_ORACLE_CHECK_ONLY (offline executor does not support the logical baseline plan)',
                             'correctness_verdict': 'DEFERRED_TO_RUNTIME_CHECK', 'error': None, 'note': 'harness compares every live read with the oracle'})
            continue
        for pr in probes:
            visible = [e for e in allev if (e['event_ts'] - base) // W['tick_ms'] <= pr['watermark_step']]
            exp = expected_rows_from_watermark(pr, stations=W['stations'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
            try:
                reqs = bind_read_requests(plan, sensor_name=pr['sensor_name'], recent=pr['recent'], historical=pr['historical'],
                                          stations=stations, complete_station_roster=True, roster_provenance='FULL_SYNTHETIC_GENERATOR_STATION_ROSTER')
                idx = physical_index(plan, visible)
                got = merge_read_results(plan, [(r, mock_cassandra_result(plan, r, idx)) for r in reqs], sensor_name=pr['sensor_name'],
                                         recent=pr['recent'], historical=pr['historical']); err = None
            except Exception as exc:
                got, err = None, repr(exc)
            ok = err is None and got == exp
            rows.append({'benchmark': 'tpcx', 'dataset': 'S0', 'deployment': d, 'v3_deployment_id': d, 'query_class': 'Q_READ_2_WINDOWS',
                         'instance_id': f"probe_{pr['logical_query_index']:03d}_step{pr['watermark_step']}", 'expected_result_hash': h(exp),
                         'actual_result_hash': h(got) if err is None else None, 'expected_rows': len(exp), 'actual_rows': len(got) if got is not None else None,
                         'plan_id': plan['plan_id'], 'semantic_validation_status': 'INDEPENDENT_ORACLE (expected_rows_from_watermark); offline physical plan execution',
                         'correctness_verdict': 'PASS' if ok else 'FAIL', 'error': err,
                         'note': 'research adaptation, not TPCx-IoT compliant; live reads are re-checked by the harness on every timed read'})
            if not ok:
                C.dump(HERE / 'failures' / f'tpcx_{d}_{pr["logical_query_index"]}.json', {'probe': str(pr), 'expected': exp, 'actual': got, 'error': err})
    write_rows('tpcx_correctness_rows.csv', rows)
    print('TPCX CORRECTNESS', len(rows), 'failed', sum(r['correctness_verdict'] != 'PASS' for r in rows))


# ------------------------------------------------------------------------------------------------ TSBS
def tsbs():
    v2 = C.REPO / 'tsbs/v2_protocolo_v1'
    for p in (v2 / 'tsbs_v1', v2 / 'frozen_design', C.PROTOCOL_DIR):
        sys.path.insert(0, str(p))
    from freeze import design_objects
    from oracle import Oracle
    from methodology.tsbs.stage9.dataset import load_cpu_dataset
    from methodology.tsbs.stage6.materializer import ReferenceMaterializer
    from methodology.tsbs.stage9.offline import IndexedReferenceFetcher
    from methodology.tsbs.stage5.runtime import bind_read_requests, execute_mock_rows
    from methodology.tsbs.stage9.benchmark import compare_values
    from methodology.tsbs.workload import METRICS
    from tsbs_instances import bind_instances
    man = C.read(STEP / 'recovery/TSBS_MASTER_MANIFEST.json')
    path = C.REPO / man['subsets']['S0-N']['double_path']
    ds = load_cpu_dataset(path, max_observations=50000)
    _, plans, writes = design_objects()
    inst, rep = bind_instances(C.read(v2 / 'data/query_instances.json'), ds['hostnames'])
    reg = C.read(C.REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json')
    m = ReferenceMaterializer(list(writes.values()), list(METRICS)); m.apply(ds['events']); fetch = IndexedReferenceFetcher(m)
    orc = Oracle(ds['events'])
    expected = {i['instance_key']: orc.answer(i['query_id'], i['params']) for i in inst}
    rows, guard = [], {'conditional_route_uses': 0, 'conditional_route_on_natural': 0, 'guard_failures': 0}
    for v in reg['variants']:
        if v['kind'] not in ('cover', 'aa_replica'):
            continue
        for i in inst:
            pid = v['v3_routes'][i['instance_key']]; plan = plans[pid]
            fam = plan['candidate_id'].split('_', 1)[0].upper()
            try:
                reqs = bind_read_requests(plan, **i['params'])          # raises if the route's runtime guard does not hold
                got = execute_mock_rows(plan, [(r, fetch(r)) for r in reqs]); err = None
            except Exception as exc:
                got, err = None, repr(exc); guard['guard_failures'] += 1
            if fam in ('TS5', 'TS6'):
                guard['conditional_route_uses'] += 1
                guard['conditional_route_on_natural'] += i['cohort'] == 'natural'
            ok = False
            if err is None:
                try:
                    compare_values(expected[i['instance_key']], got, rel_tol=1e-9, abs_tol=1e-8); ok = True
                except AssertionError as exc:
                    err = 'oracle mismatch: ' + str(exc)[:200]
            rows.append({'benchmark': 'tsbs', 'dataset': 'S0-NESTED', 'deployment': v['label'], 'v3_deployment_id': v.get('v3_deployment_id'),
                         'query_class': f"{i['query_id']}:{i['cohort']}", 'instance_id': i['instance_key'], 'expected_result_hash': h(expected[i['instance_key']]),
                         'actual_result_hash': h(got) if got is not None else None, 'expected_rows': len(expected[i['instance_key']]) if hasattr(expected[i['instance_key']], '__len__') else 1,
                         'actual_rows': len(got) if hasattr(got, '__len__') else None, 'plan_id': pid,
                         'semantic_validation_status': 'INDEPENDENT_ORACLE (tsbs_v1/oracle.py on S0-NESTED); plan executed on the reference materialization',
                         'correctness_verdict': 'PASS' if ok else 'FAIL', 'error': err, 'note': f'route family {fam}'})
            if not ok:
                C.dump(HERE / 'failures' / f"tsbs_{v['label']}_{i['instance_key']}.json", {'instance': i, 'route': pid, 'error': err})
    for i in inst:                                                        # baseline: Cassandra-specific series_bigint fetch
        rows.append({'benchmark': 'tsbs', 'dataset': 'S0-NESTED', 'deployment': 'B_tsbs_series_bigint', 'v3_deployment_id': None,
                     'query_class': f"{i['query_id']}:{i['cohort']}", 'instance_id': i['instance_key'], 'expected_result_hash': h(expected[i['instance_key']]),
                     'actual_result_hash': None, 'expected_rows': None, 'actual_rows': None, 'plan_id': f"{i['query_id']}__ts0_metric_raw (series_bigint)",
                     'semantic_validation_status': 'RUNTIME_ORACLE_CHECK_ONLY (baseline fetch is Cassandra-specific; every live answer is checked by the harness)',
                     'correctness_verdict': 'DEFERRED_TO_RUNTIME_CHECK', 'error': None, 'note': ''})
    write_rows('tsbs_correctness_rows.csv', rows)
    C.dump(HERE / 'tsbs_route_guards.json', {**guard, 'binding': rep, 'dataset': str(path.relative_to(C.REPO)),
                                              'oracle_recomputed_from': 'S0-NESTED events (not S0-HISTORICAL)'})
    print('TSBS CORRECTNESS', len(rows), 'failed', sum(r['correctness_verdict'] == 'FAIL' for r in rows), guard)


# ------------------------------------------------------------------------------------------------ gate
def gate():
    rows = []
    sources = {'iot': HERE / 'iot_run/iot_correctness_rows.csv', 'tpcx': HERE / 'tpcx_correctness_rows.csv', 'tsbs': HERE / 'tsbs_correctness_rows.csv'}
    for b, p in sources.items():
        if p.exists():
            with p.open() as f:
                rows += list(csv.DictReader(f))
    write_rows('QUERY_CORRECTNESS.csv', rows)
    summ = {}
    for b in ('iot', 'tpcx', 'tsbs'):
        r = [x for x in rows if x['benchmark'] == b]
        fail = [x for x in r if x['correctness_verdict'] == 'FAIL']
        summ[b] = {'checked': len(r), 'pass': sum(x['correctness_verdict'] == 'PASS' for x in r), 'fail': len(fail),
                   'deferred_runtime': sum(x['correctness_verdict'] == 'DEFERRED_TO_RUNTIME_CHECK' for x in r),
                   'deployments': sorted({x['deployment'] for x in r}), 'instances': len({x['instance_id'] for x in r}),
                   'failures_preserved_in': str(HERE / 'failures') if fail else None}
    C.dump(HERE / 'ORACLE_COMPARISON.json', {'created_utc': C.now(), 'per_benchmark': summ,
                                              'iot_q1_i00': [x for x in rows if x['instance_id'] == 'Q1_I00'][:6]})
    upstream = {
        'iot': {'status': 'BLOCKED_UPSTREAM_SEMANTIC_VALIDATION',
                'reason': 'frozen upstream iot-benchmark 62e0dc10 builds its IoTDB 2.0 client (module iotdb-2.0) against iotdb-session '
                          '2.0.11-260701-SNAPSHOT, which is not published any more (HTTP 404 on repository.apache.org snapshots); no local apache/iotdb '
                          'image; module never compiled. Reproducing the native SQL would require substituting a released 2.0.x client/server '
                          '(a declared version deviation), pulling an IoTDB image and a JSON->Query bridge. Decision (user, Step 4): record BLOCKED.',
                'command_attempted': ['curl .../iotdb-session/2.0.11-260701-SNAPSHOT/maven-metadata.xml -> 404', 'docker images | grep iotdb -> none'],
                'missing_resource': 'iotdb-session 2.0.11-260701-SNAPSHOT (frozen dependency) and an IoTDB 2.0 server',
                'next_executable_command': 'mvn -pl iotdb-2.0 -am -Diotdb.version=2.0.12 package && docker run -d --name sl_s4_iotdb apache/iotdb:2.0.12-standalone',
                'internal_evidence': 'Cassandra deployments vs source_oracle (INTERNAL_ORACLE) - reported separately; NOT independent upstream validation',
                'upstream_equivalence_verified': False},
        'tpcx': {'status': 'RESEARCH_ADAPTATION_NOT_TPCX_COMPLIANT', 'oracle': 'INDEPENDENT_ORACLE (narrow-slice regeneration)', 'official_kit_used': False},
        'tsbs': {'status': 'OFFICIAL_DATA_GENERATOR_DERIVED_NESTED_SUBSETS + FROZEN_PROJECT_QUERY_INSTANCES', 'oracle': 'INDEPENDENT_ORACLE (tsbs_v1/oracle.py)',
                 'official_query_generator_used': False},
    }
    C.dump(HERE / 'UPSTREAM_FIDELITY_STATUS.json', upstream)
    g = {}
    for b in ('iot', 'tpcx', 'tsbs'):
        s = summ[b]
        expected_n = {'iot': 229 * 6, 'tpcx': 10 * 120, 'tsbs': 25 * 96 + 96}[b]
        ok = s['checked'] == expected_n and s['fail'] == 0
        g[b] = {'gate': 'PASS' if ok else 'FAIL', 'checked': s['checked'], 'expected_checks': expected_n, 'failures': s['fail'],
                'gate_definition': {'iot': 'every (deployment, instance) answer from live Cassandra equals the INTERNAL source oracle '
                                           '(upstream validation BLOCKED, declared)',
                                    'tpcx': 'every frozen route x probe equals the independent oracle offline; live reads re-checked at runtime',
                                    'tsbs': 'every V3 route x instance on S0-NESTED equals the independent oracle; baseline checked at runtime'}[b]}
    C.dump(HERE / 'CORRECTNESS_GATE.json', {**g, 'created_utc': C.now(),
                                            'policy': 'only benchmarks with gate=PASS may enter Step 4C; incorrect responses never enter performance comparisons'})
    print('GATE', {b: v['gate'] for b, v in g.items()})


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'iot':
        sys.exit(subprocess.run([sys.executable, str(STEP / 'benchmark/run_iot.py'), 'correctness', '--out', str(HERE / 'iot_run')]).returncode)
    {'tpcx': tpcx, 'tsbs': tsbs, 'gate': gate}[cmd]()
