"""Step 6 correctness of one materialized deployment (bounded memory).

1. EXHAUSTIVE read-back (when declared for the scale): every physical table is scanned by token ranges at LOCAL_QUORUM
   (4 processes, CPUs 8-11); row count and order-independent multiset digest of the written columns must equal the
   counts/digests accumulated by the loader while it executed the frozen materializer. This proves no missing,
   duplicated or altered physical record (logical coverage, expected table count, entity coverage).
2. SAMPLED independent oracle queries:
   IoT  : all 229 catalog instances through the frozen dispatch (M.execute) vs the source oracle over d_0..d_8
          (the only devices referenced; nested-identical to S0). Internal validation; upstream remains
          BLOCKED_UPSTREAM_SEMANTIC_VALIDATION.
   TPCx : 12 probes at the seed watermark and 12 at the final watermark (frozen make_probe + read_probe, all stations)
          vs the independent closed-form oracle expected_rows_from_watermark.
   TSBS : the 60 instances with complete_host_roster = false (hosts in shard 0) through the V3 routes (Step 4 logic) or the
          baseline path vs the frozen independent Oracle over shard-0 events; covers TS5/TS6 rollup and dimension routes.
"""
from __future__ import annotations

import importlib
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402
import loader6 as LD  # noqa: E402

MINT, MAXT = -2 ** 63, 2 ** 63 - 1


def ranges(n):
    step = (MAXT - MINT) // n
    edges = [MINT + i * step for i in range(n)] + [MAXT]
    return list(zip(edges[:-1], edges[1:]))


def _scan(args):
    keyspace, table, pk, cols, types, rngs, cpu, log_dir = args
    os.sched_setaffinity(0, {cpu})
    cl, s = LD._connect(log_dir, keyspace)
    q = LD.with_retry(lambda: s.prepare(f'SELECT {",".join(cols)} FROM {table} WHERE token({",".join(pk)}) > ? AND token({",".join(pk)}) <= ?'), C.CFG['loader']['retry'])
    q.fetch_size = 5000
    n, d = 0, 0
    retry = C.CFG['loader']['retry']; retries = __import__('collections').Counter()

    def one_range(lo, hi):                                # whole range re-read on a retryable error (idempotent)
        nn, dd = 0, 0
        for r in s.execute(q, (lo, hi)):
            nn += 1; dd = (dd + LD.row_hash(table, cols, list(r), types)) % LD.MOD
        return nn, dd
    for lo, hi in rngs:
        nn, dd = LD.with_retry(lambda: one_range(lo, hi), retry, retries); n += nn; d = (d + dd) % LD.MOD
    # (lo, hi] ranges cover the ring; Murmur3 never assigns the minimum token (-2**63) to a key (it is the ring
    # sentinel: `token(k) = -2**63` would re-read the whole ring), so no separate query for it.
    cl.shutdown()
    return n, d


def exhaustive(keyspace, load, log_dir, scale=None):
    cl, s = LD._connect(log_dir, keyspace)
    types = LD.column_types(s, keyspace)
    pks = {}
    for r in s.execute('SELECT table_name, column_name, kind, position FROM system_schema.columns WHERE keyspace_name=%s', (keyspace,)):
        if r.kind == 'partition_key':
            pks.setdefault(r.table_name, []).append((r.position, r.column_name))
    cl.shutdown()
    tables = sorted(types)
    out = {'tables_in_keyspace': tables, 'tables_expected': sorted(load['writes_per_table']), 'per_table': {}}
    cpus = LD.workers_for(scale)['worker_cpus'] if scale else C.CFG['loader']['worker_cpus']; rr = ranges(256)
    with mp.get_context('spawn').Pool(len(cpus)) as pool:
        for t in tables:
            cols = load['columns_per_table'].get(t) or sorted(types[t])
            pk = [c for _, c in sorted(pks[t])]
            jobs = [(keyspace, t, pk, cols, types[t], rr[i::len(cpus)], cpu, str(log_dir)) for i, cpu in enumerate(cpus)]
            t0 = time.time(); res = pool.map(_scan, jobs)
            n = sum(x[0] for x in res); d = sum(x[1] for x in res) % LD.MOD
            exp_n = load['writes_per_table'].get(t); exp_d = load['digest_per_table'].get(t)
            out['per_table'][t] = {'rows_read': n, 'rows_written': exp_n, 'digest_equal': format(d, 'x') == exp_d,
                                   'count_equal': n == exp_n, 'scan_seconds': round(time.time() - t0, 1),
                                   'columns_extra_in_table': sorted(set(types[t]) - set(cols))}
    out['table_set_equal'] = out['tables_in_keyspace'] == out['tables_expected']
    out['status'] = 'PASS' if out['table_set_equal'] and all(v['count_equal'] and v['digest_equal'] for v in out['per_table'].values()) else 'FAIL'
    return out


# ------------------------------------------------------------------------------------------------ sampled oracle queries
def oracle_iot(B, keyspace, v, log_dir):
    from v4_rev2.runtime_helpers import DAY
    cl, s = LD._connect(log_dir, keyspace)
    days = {r['timestamp'] // DAY for r in B.s0_rows}
    labels = ['BASELINE_ORIGINAL', 'BASELINE_Q8_OPTIMIZED'] if v['kind'] == 'baseline' else [v['label']]
    res = {'checked': 0, 'failed': []}
    for lab in labels:
        for iid, q in B.R.instances():
            got, _tr = B.M.execute(s, q, lab, B.covers, B.catalog, B.sensors, days, B.oracle)
            exp = B.oracle(B.s0_rows, q)
            res['checked'] += 1
            if B.R.canon_hash(got) != B.R.canon_hash(exp):
                res['failed'].append(f'{lab}:{iid}')
    cl.shutdown()
    res['status'] = 'PASS' if not res['failed'] else 'FAIL'
    res['scope'] = '229 instances per label vs source oracle over d_0..d_8 (INTERNAL; upstream BLOCKED_UPSTREAM_SEMANTIC_VALIDATION)'
    return res


def oracle_tpcx(B, keyspace, v, scale, phase, log_dir):
    from methodology.tpcx_iot.stage91.experiment import expected_rows_from_watermark, make_probe
    w = C.CFG['tpcx_workload']; st = C.CFG['scales']['tpcx'][scale]['stations']
    step = w['seed_steps'] - 1 if phase == 'seed' else w['seed_steps'] + w['dynamic_steps'] - 1
    cl, s = LD._connect(log_dir, keyspace)
    client = type('X', (), {})(); client.session = s; client.prepared = {}
    client.get_prepared = lambda cql: client.prepared.setdefault(cql, s.prepare(cql)) if cql not in client.prepared else client.prepared[cql]
    h = B.comp[v['deployment_id']]; plan = B.reads[h['route']['Q_READ_2_WINDOWS']['candidate_id']]
    stations = [f'ST{x:03}' for x in range(st)]; res = {'checked': 0, 'failed': [], 'watermark_step': step}
    for j in range(12):
        p = make_probe(step, 20000 + j, sensors=w['sensors'], tick_ms=w['tick_ms'])
        got, _, _ = B.X.CassandraClient.read_probe(client, plan, p, stations)
        res['checked'] += 1
        if got != expected_rows_from_watermark(p, stations=st, tick_ms=w['tick_ms'], pad_bytes=w['pad_bytes']):
            res['failed'].append(j)
    cl.shutdown()
    res['status'] = 'PASS' if not res['failed'] else 'FAIL'
    res['scope'] = '12 frozen probes (2 windows, all stations) vs closed-form independent oracle'
    return res


def oracle_tsbs(B, keyspace, v, log_dir):
    TS = C.REPO / 'tsbs/v2_protocolo_v1/tsbs_v1'; sys.path.insert(0, str(TS))
    from oracle import Oracle
    ds = B.load_cpu_dataset(C.TMP / 'tsbs_shards/shard_0000.txt.gz', max_observations=50000)
    inst = [i for i in json.loads((C.STEP5 / 'benchmark/tsbs/nested_run1_BOUND_INSTANCES.json').read_text())
            if not i['params'].get('complete_host_roster')]
    orc = Oracle(ds['events'])
    cl, s = LD._connect(log_dir, keyspace); cl.shutdown()
    from cassandra.cluster import Cluster
    cluster = Cluster(['127.0.0.1']); sess = B.M.Session(cluster, keyspace)
    from methodology.tsbs.stage5.runtime import bind_read_requests, execute_mock_rows
    baseline = v['kind'] == 'baseline'; dep = B.deps.get(v['deployment_id']); res = {'checked': 0, 'failed': []}
    for i in inst:
        exp = orc.answer(i['query_id'], i['params'])
        if baseline:
            got, _, _ = B.M.run_query(sess, None, i, B.plans, ds, 600, True)
        else:
            plan = B.plans[dep['v3_routes'][i['instance_key']]]
            reqs = bind_read_requests(plan, **i['params'])
            got = execute_mock_rows(plan, [(r, sess.fetch(r)) for r in reqs])
        res['checked'] += 1
        if not B.M.compare(exp, got):
            res['failed'].append(i['instance_key'])
    cluster.shutdown()
    res['status'] = 'PASS' if not res['failed'] else 'FAIL'
    res['scope'] = ('60 non-complete-roster instances (hosts within shard 0) via V3 routes / baseline path vs frozen independent Oracle; '
                    '36 complete-roster instances not re-bound at scale (their roster changes); aggregates also covered by the exhaustive digest')
    return res


def validate(bench, v, scale, keyspace, load, log_dir, phase=None, exhaustive_scan=True):
    B = LD.Bench(bench); out = {'utc': C.now(), 'keyspace': keyspace}
    t0 = time.time()
    out['exhaustive'] = exhaustive(keyspace, load, log_dir, scale) if exhaustive_scan else {'status': 'NOT_RUN', 'reason': 'sampled-only scale'}
    out['exhaustive_seconds'] = round(time.time() - t0, 1)
    fn = {'iot': lambda: oracle_iot(B, keyspace, v, log_dir), 'tpcx': lambda: oracle_tpcx(B, keyspace, v, scale, phase, log_dir),
          'tsbs': lambda: oracle_tsbs(B, keyspace, v, log_dir)}[bench]
    out['oracle'] = LD.with_retry(fn, C.CFG['loader']['retry'])   # the whole sampled oracle step is re-run on a stall
    out['mode'] = 'EXHAUSTIVE_READBACK + SAMPLED_ORACLE' if exhaustive_scan else 'SAMPLED_ORACLE_ONLY'
    out['status'] = 'PASS' if out['oracle']['status'] == 'PASS' and out['exhaustive']['status'] in ('PASS', 'NOT_RUN') else 'FAIL'
    return out
