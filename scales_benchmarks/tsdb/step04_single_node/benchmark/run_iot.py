"""Step 4 IoT-Benchmark harness: S0, Cassandra 4.1.12, 1 node, RF=1, LOCAL_QUORUM, 229 frozen query instances.

Reuses UNCHANGED frozen V2 components (iot_benchmark/v2_protocolo_v1/iot_v1/measure.py::execute -> rev3 dispatch,
iot_pipeline._materialize, reference_baseline, source_oracle, offline.compare) and protocol v1 (cassandra_env:
dedicated container by digest, cold restart + flush gate before each repetition, isolation guard, seeded
counterbalanced interleaving, discarded-window policy). Only the outer loop changes: it iterates the 229 parameter
instances of the Step 2 catalog (instead of 1 instance per class) and records the instance id.

    python run_iot.py correctness --out DIR     # one execution per (deployment, instance) vs the source oracle
    python run_iot.py benchmark   --out DIR     # 5 repetitions x (10 warm-ups + 60 rounds) per instance and deployment
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import time
import traceback
from pathlib import Path

STEP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STEP))
import common_s4 as C  # noqa: E402

IOT_V2 = C.REPO / 'iot_benchmark/v2_protocolo_v1'
sys.path.insert(0, str(IOT_V2 / 'iot_v1'))
import measure as M  # noqa: E402  (frozen V2 harness module; only its functions are reused)

E = M.E
CONTAINERS = {'correctness': ('sl_s4_iot_correctness', 9191), 'benchmark': ('sl_s4_iot_s0_bench', 9181)}
PREFIX = {'correctness': 'sl_s4_iotc_', 'benchmark': 'sl_s4_iot_'}
CATALOG = C.REPO / 'scales_benchmarks/tsdb/step02_contracts/04_iot_query_instance_catalog.json'
RAW_COLS = ['rep', 'attempt', 'round', 'query_id', 'instance_id', 'variant', 'position', 'latency_ms', 'execute_calls',
            'iterated_rows', 'fallbacks', 'physical_plan', 'plan_id', 'oracle_ok']


def variants():
    """Measured set derived from the frozen manifests: V3 complete space (mapped to the V2 labels that carry the frozen
    routes), the V2 external references and an A/A replica of HBench V3 rank 1 (separate keyspace)."""
    v2 = C.read(IOT_V2 / 'PREREGISTRATION_IOT_V1.json')
    v3 = C.read(C.REPO / 'iot_benchmark/v3_unified/PREREGISTRATION_V3.json')
    space = C.read(C.REPO / 'iot_benchmark/v3_unified/prebenchmark/06_complete_deployments.json')['complete_ids']
    byl = {v['label']: v for v in v2['variants']}
    out = [{'label': v['label'], 'base': v['label'], 'kind': 'baseline', 'ks': 'reference', 'v3_deployment_id': None, 'in_hbench_v3': False}
           for v in v2['variants'] if v['kind'] == 'baseline']
    for did in space:
        lab = v3['v3_to_v2_variant'][did]
        out.append({'label': lab, 'base': lab, 'kind': 'cover', 'ks': byl[lab]['keyspace_tail'], 'v3_deployment_id': did,
                    'in_hbench_v3': did in v3['hbench_v3_ranked'], 'tables': byl[lab]['candidates']})
    top = v3['v3_to_v2_variant'][v3['hbench_v3_ranked'][0]]
    out.append({'label': top + '_AA', 'base': top, 'kind': 'aa_replica', 'ks': byl[top]['keyspace_tail'] + '_aa',
                'v3_deployment_id': v3['hbench_v3_ranked'][0], 'in_hbench_v3': False, 'replica_of': top})
    return out, [[top, top + '_AA'], [top, 'BASELINE_Q8_OPTIMIZED']]


def instances():
    cat = C.read(CATALOG)
    if len(cat['instances']) != 229:
        raise SystemExit('expected 229 catalog instances')
    return [(i['instance_id'], i['schemalens_query_object']) for i in cat['instances']]


def canon_hash(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=repr).encode()).hexdigest()


def nrows(x):
    return len(x) if isinstance(x, (list, tuple, dict)) else 1


def materialize(cluster, vs, prefix, rows, sensors, covers, policy, out, status):
    """CREATE-only keyspaces (fail if present), one per distinct physical keyspace; disk gate before each load."""
    from iot_pipeline.stage9 import _materialize
    from iot_pipeline.reference_baseline import table_ddl
    from v4_rev2.runtime_helpers import load_wide
    s = cluster.connect(); C.verify_consistency(s)
    load, done = [], {}
    for v in vs:
        ks = prefix + v['ks']
        if ks in done:
            continue
        if list(s.execute('SELECT keyspace_name FROM system_schema.keyspaces WHERE keyspace_name=%s', (ks,))):
            raise FileExistsError('keyspace exists: ' + ks)
        C.disk_gate(50 * 1024 ** 2, out / 'disk_checks.jsonl', f'before load {ks}')
        s.execute(f"CREATE KEYSPACE {ks} WITH replication = {{'class':'SimpleStrategy','replication_factor':1}}")
        s.set_keyspace(ks)
        t0 = time.perf_counter_ns()
        if v['kind'] == 'baseline':
            s.execute(table_ddl(sensors)); writes = load_wide(s, rows, sensors, 'iot_reference_table', False)
        else:
            writes = sum(_materialize(s, covers[v['base']], rows, sensors, policy).values())
        sec = (time.perf_counter_ns() - t0) / 1e9
        load.append({'keyspace': ks, 'deployment': v['label'] if v['kind'] != 'baseline' else 'REFERENCE', 'physical_writes': writes,
                     'load_seconds': round(sec, 4), 'writes_per_second': round(writes / sec, 1)})
        done[ks] = True
        status(phase='load', keyspace=ks, seconds=round(sec, 2), writes=writes)
    s.shutdown()
    return load, sorted(done)


class Status:
    def __init__(self, out):
        self.p = Path(out) / 'status.json'; self.d = {}

    def __call__(self, **kw):
        self.d.update(kw); self.d['updated_utc'] = C.now(); C.dump(self.p, self.d); print(json.dumps(kw, default=str), flush=True)


def setup(mode, out):
    """Container, data load, flush, storage at the declared stable point. Returns context."""
    proto = E.protocol()
    os.sched_setaffinity(0, set(proto['environment']['client_cpu_affinity']))
    out.mkdir(parents=True, exist_ok=False)
    status = Status(out)
    cl = C.set_consistency()
    container, port = CONTAINERS[mode]
    vs, aa = variants()
    rows, _pilot, catalog, covers, oracle, policy = M.load_inputs()
    from v4_rev2.runtime_helpers import DAY
    sensors = sorted({r['sensor_name'] for r in rows}); days = {r['timestamp'] // DAY for r in rows}
    inst = instances()
    expected = {iid: oracle(rows, q) for iid, q in inst}
    C.patch_env(E, out, container, 2 * 1024 ** 3, f'iot-{mode}')
    E.start_container(container, port, proto)
    pre = E.preflight(container, port)
    if pre['cassandra_release_version'] != proto['environment']['cassandra_release_version']:
        raise ValueError('Cassandra version differs from protocol')
    from cassandra.cluster import Cluster
    cluster = Cluster(['127.0.0.1'], port=port)
    load, names = materialize(cluster, vs, PREFIX[mode], rows, sensors, covers, policy, out, status)
    cluster.shutdown()
    E.flush(container, names); E.wait_compactions(container)
    st = E.tablestats(container, names)       # patched: also records physical bytes + compactionstats
    with (out / 'storage_tables.csv').open('w', newline='') as f:
        rr = [{'keyspace': k[0], 'table': k[1], **v} for k, v in sorted(st.items())]
        w = csv.DictWriter(f, fieldnames=list(rr[0])); w.writeheader(); w.writerows(rr)
    with (out / 'load.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(load[0])); w.writeheader(); w.writerows(load)
    return dict(proto=proto, status=status, cl=cl, container=container, port=port, vs=vs, aa=aa, rows=rows, catalog=catalog,
                covers=covers, oracle=oracle, sensors=sensors, days=days, inst=inst, expected=expected, names=names, preflight=pre,
                prefix=PREFIX[mode])


def sessions_for(cluster, ctx):
    return {v['label']: cluster.connect(ctx['prefix'] + v['ks']) for v in ctx['vs']}


def run_one(ctx, sess, v, q):
    return M.execute(sess[v['label']], q, v['base'], ctx['covers'], ctx['catalog'], ctx['sensors'], ctx['days'], ctx['oracle'])


def correctness(out):
    from iot_pipeline.offline import compare
    from cassandra.cluster import Cluster
    ctx = setup('correctness', out)
    rows_out = []
    try:
        cluster = Cluster(['127.0.0.1'], port=ctx['port'])
        sess = sessions_for(cluster, ctx)
        for v in ctx['vs']:
            for iid, q in ctx['inst']:
                exp = ctx['expected'][iid]
                try:
                    got, tr = run_one(ctx, sess, v, q); err = None
                except Exception as exc:              # preserved, never hidden
                    got, tr, err = None, {}, repr(exc)
                ok = err is None and compare(got, exp)
                rows_out.append({'benchmark': 'iot', 'dataset': 'S0', 'deployment': v['label'], 'v3_deployment_id': v['v3_deployment_id'],
                                 'query_class': q['query_id'], 'instance_id': iid, 'expected_result_hash': canon_hash(exp),
                                 'actual_result_hash': canon_hash(got) if err is None else None, 'expected_rows': nrows(exp),
                                 'actual_rows': nrows(got) if err is None else None, 'plan_id': tr.get('plan_id'),
                                 'semantic_validation_status': 'INTERNAL_SOURCE_ORACLE (upstream IoTDB: BLOCKED)',
                                 'correctness_verdict': 'PASS' if ok else 'FAIL', 'error': err,
                                 'note': 'historical empty instance' if iid == 'Q1_I00' else ''})
                if not ok:
                    C.dump(out / 'failures' / f"{v['label']}__{iid}.json", {'instance': q, 'expected': exp, 'actual': got, 'error': err})
        cluster.shutdown()
    finally:
        subprocess.run(['docker', 'stop', ctx['container']], capture_output=True)
    with (out / 'iot_correctness_rows.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)
    C.dump(out / 'manifest.json', {'mode': 'correctness', 'consistency': ctx['cl'], 'preflight': ctx['preflight'], 'checked': len(rows_out),
                                   'failed': sum(r['correctness_verdict'] != 'PASS' for r in rows_out), 'variants': ctx['vs']})
    print('IOT CORRECTNESS', len(rows_out), 'failed', sum(r['correctness_verdict'] != 'PASS' for r in rows_out))


def benchmark(out, reps=None, warm=None, rounds=None, seed=None):
    from iot_pipeline.offline import compare
    from cassandra.cluster import Cluster
    frozen = C.read(STEP / 'manifests/PROTOCOL_FREEZE.json')['iot']
    reps, warm, rounds, seed = reps or frozen['repetitions'], warm or frozen['warmup_per_instance_variant'], \
        rounds or frozen['timed_rounds_per_instance_variant'], seed or frozen['measurement_seed_base']
    ctx = setup('benchmark', out)
    st = ctx['status']; labels = [v['label'] for v in ctx['vs']]; byl = {v['label']: v for v in ctx['vs']}
    manifest = {'benchmark': 'iot', 'dataset': 'S0', 'nodes': 1, 'rf': 1, 'consistency': ctx['cl'], 'container': ctx['container'],
                'preflight': ctx['preflight'], 'variants': ctx['vs'], 'aa_pairs': ctx['aa'], 'reps': reps, 'warmup': warm, 'rounds': rounds,
                'instances': len(ctx['inst']), 'repetitions': [], 'started_utc': C.now()}
    raw_path = out / 'raw_latencies.csv'
    try:
        for rep in range(1, reps + 1):
            for attempt in (1, 2, 3):
                rest = E.restart(ctx['container'], ctx['port'])          # patched: disk gate first
                gate = E.flush_gate(ctx['container'], ctx['names'])
                if not gate['passed']:
                    raise AssertionError('flush gate failed')
                cluster = Cluster(['127.0.0.1'], port=ctx['port']); sess = sessions_for(cluster, ctx)
                for iid, q in ctx['inst']:                                    # oracle pre-check of every route
                    for lab in labels:
                        got, _ = run_one(ctx, sess, byl[lab], q)
                        if not compare(got, ctx['expected'][iid]):
                            raise AssertionError(f'precheck oracle mismatch {lab} {iid}')
                rng = random.Random(seed + 1000 * rep + attempt)
                st(phase='window_start', rep=rep, attempt=attempt, restart_s=round(rest, 1))
                buf = []; t0 = time.time()
                with E.IsolationGuard(ctx['port'], ctx['names'], 15.0) as guard:
                    for _ in range(warm):
                        for iid, q in ctx['inst']:
                            for lab in labels:
                                got, _ = run_one(ctx, sess, byl[lab], q)
                                if not compare(got, ctx['expected'][iid]):
                                    raise AssertionError(f'warmup oracle mismatch {lab} {iid}')
                    for rnd in range(1, rounds + 1):
                        order_i = list(ctx['inst']); rng.shuffle(order_i)
                        for iid, q in order_i:
                            order = list(labels); rng.shuffle(order)
                            if rnd % 2 == 0:
                                order.reverse()
                            for pos, lab in enumerate(order, 1):
                                t1 = time.perf_counter_ns()
                                got, tr = run_one(ctx, sess, byl[lab], q)
                                el = (time.perf_counter_ns() - t1) / 1e6
                                if not compare(got, ctx['expected'][iid]):
                                    raise AssertionError(f'timed oracle mismatch {lab} {iid} rep {rep}')
                                buf.append({'rep': rep, 'attempt': attempt, 'round': rnd, 'query_id': q['query_id'], 'instance_id': iid,
                                            'variant': lab, 'position': pos, 'latency_ms': round(el, 6), 'execute_calls': tr['execute_calls'],
                                            'iterated_rows': tr['iterated_rows'], 'fallbacks': tr['fallbacks'], 'physical_plan': tr['physical_plan'],
                                            'plan_id': tr['plan_id'], 'oracle_ok': True})
                        if rnd % 10 == 0:
                            st(phase='timed_window', rep=rep, round=rnd, of=rounds, elapsed_s=round(time.time() - t0, 1))
                cluster.shutdown()
                g = guard.report()
                manifest['repetitions'].append({'rep': rep, 'attempt': attempt, 'restart_seconds': rest, 'flush_gate': gate['passed'],
                                                'isolation_guard': g, 'raw_rows': len(buf), 'window_seconds': round(time.time() - t0, 1)})
                target = raw_path if g['passed'] else out / 'discarded' / f'rep{rep}_attempt{attempt}.csv'
                target.parent.mkdir(exist_ok=True)
                new = not target.exists()
                with target.open('a', newline='') as f:
                    w = csv.DictWriter(f, fieldnames=RAW_COLS)
                    if new:
                        w.writeheader()
                    w.writerows(buf)
                C.dump(out / 'manifest_partial.json', manifest)
                if g['passed']:
                    break
                st(phase='window_discarded', rep=rep, attempt=attempt)
            else:
                raise RuntimeError(f'rep {rep}: isolation guard failed 3 times')
            st(phase='rep_done', rep=rep, of=reps)
        manifest['status'] = 'COMPLETE'; manifest['finished_utc'] = C.now(); manifest['postflight'] = E.preflight(ctx['container'], ctx['port'])
        C.dump(out / 'manifest.json', manifest); st(phase='complete')
    except BaseException as exc:
        manifest.update(status='FAILED', error=repr(exc), traceback=traceback.format_exc())
        C.dump(out / 'failure_manifest.json', manifest); st(phase='failed', error=repr(exc))
        raise
    finally:
        subprocess.run(['docker', 'stop', ctx['container']], capture_output=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['correctness', 'benchmark'])
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    (correctness if a.mode == 'correctness' else benchmark)(a.out.resolve())
