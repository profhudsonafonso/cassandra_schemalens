"""Step 6 bounded-memory, concurrent loader that executes the FROZEN materializers unchanged.

Design (declared in config/calibration_config.json -> loader.declared_difference):
  * the frozen loading functions are called on bounded units:
      IoT  : one device   -> iot_pipeline.stage9._materialize / v4_rev2.runtime_helpers.load_wide (+ reference_baseline.table_ddl)
      TSBS : one shard of 40 hosts (native TSBS lines, read by the frozen load_cpu_dataset) -> tsbs_v1.measure.load_variant
      TPCx : one chunk of 10 steps -> stage9.experiment.CassandraClient.execute_write (frozen physical_row) for every table
  * every unit receives AsyncProxy instead of a driver Session: DDL and system-schema statements pass through in the
    parent's first unit and are skipped (and recorded) in worker units; each bound-statement write becomes a bounded
    concurrent execute_async with idempotent retry (same statement, same values);
  * the only cross-unit table, TSBS ts5_global_max_minute (max usage_user per minute over ALL hosts), is diverted:
    per-unit partial rows are merged exactly (max of maxima) and written once at the end;
  * every written row also enters an order-independent multiset digest per table (sum of SHA-256 mod 2**256) so
    that a full read-back can prove exact content equality (validate6.py).
"""
from __future__ import annotations

import collections
import csv
import gzip
import hashlib
import importlib
import json
import multiprocessing as mp
import os
import re
import resource
import sys
import time
import traceback
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402

REPO = C.REPO
MOD = 2 ** 256
INSERT_RE = re.compile(r'INSERT\s+INTO\s+([A-Za-z_][\w.]*)\s*\(([^)]*)\)', re.I)


# ------------------------------------------------------------------------------------------------ canonical row digest
def canon(v, typ):
    """Canonical text of one cell, identical for the written Python value and the value decoded by the driver."""
    if v is None:
        return 'NULL'
    if typ in ('double', 'float'):
        return repr(float(v))
    if typ in ('bigint', 'int', 'smallint', 'tinyint', 'varint', 'counter'):
        return str(int(v))
    if typ == 'boolean':
        return str(bool(v))
    return str(v)                      # text, uuid, date ('YYYY-MM-DD' both ways), timestamp handled as str


def row_hash(table, cols, vals, types):
    s = table + '|' + '|'.join(f'{c}={canon(v, types[c])}' for c, v in zip(cols, vals))
    return int.from_bytes(hashlib.sha256(s.encode()).digest(), 'big')


def column_types(session, keyspace):
    rows = with_retry(lambda: list(session.execute('SELECT table_name, column_name, type FROM system_schema.columns WHERE keyspace_name=%s',
                                                   (keyspace,))), C.CFG['loader']['retry'])
    out = collections.defaultdict(dict)
    for r in rows:
        out[r.table_name][r.column_name] = r.type
    return dict(out)


def with_retry(fn, retry, counter=None):
    """Run an idempotent driver call; retry retryable errors with the declared backoff (host stalls, timeouts)."""
    for i, wait in enumerate([0] + list(retry['backoff_s'])):
        if wait:
            time.sleep(wait)
        try:
            return fn()
        except Exception as exc:                      # noqa: BLE001
            if type(exc).__name__ not in retry['retryable'] or i == len(retry['backoff_s']):
                raise
            if counter is not None:
                counter[type(exc).__name__] += 1


# ------------------------------------------------------------------------------------------------ session proxy
class AsyncProxy:
    """Session look-alike handed to the frozen loaders."""

    def __init__(self, session, mode, window, retry, divert=None, log=None):
        self.s, self.mode, self.window, self.retry = session, mode, window, retry
        self.divert = divert or {}                    # table -> callable(cols, values)
        self.inflight = collections.deque()
        self.writes = collections.Counter(); self.digest = collections.Counter(); self.retries = collections.Counter()
        self.skipped_ddl = []; self.log = log; self.types = None; self.stmt_meta = {}

    # attributes used by frozen code
    @property
    def keyspace(self):
        return self.s.keyspace

    def set_keyspace(self, ks):
        with_retry(lambda: self.s.set_keyspace(ks), self.retry, self.retries); self.types = column_types(self.s, ks)

    def prepare(self, q):
        return with_retry(lambda: self.s.prepare(q), self.retry, self.retries)

    def shutdown(self):
        pass

    def connect(self, *a, **k):                       # lets the proxy stand in for a Cluster as well
        return self

    def execute(self, query, params=None, *a, **k):
        if isinstance(query, str):
            q = query.strip()
            if self.mode == 'worker':
                if re.match(r'(CREATE|ALTER|DROP)\s', q, re.I):
                    self.skipped_ddl.append(q[:200]); return []
                if 'system_schema.keyspaces' in q:
                    return []                         # frozen 'keyspace must not exist' guard (parent already checked)
            res = with_retry(lambda: self.s.execute(query, params), self.retry, self.retries)
            if re.match(r'(CREATE|ALTER)\s', q, re.I) and self.s.keyspace:
                self.types = column_types(self.s, self.s.keyspace)
            return res
        meta = self._meta(query)
        table, cols = meta
        if table in self.divert:
            self.divert[table](cols, params); return None
        if self.types is None or table not in self.types:
            self.types = column_types(self.s, self.s.keyspace)
        self.digest[table] = (self.digest[table] + row_hash(table, cols, params, self.types[table])) % MOD
        self.writes[table] += 1
        self._submit(query, params)
        return None

    def _meta(self, stmt):
        m = self.stmt_meta.get(stmt.query_id)
        if m is None:
            g = INSERT_RE.search(stmt.query_string)
            if not g:
                raise ValueError('Step 6 loader accepts only INSERT writes: ' + stmt.query_string[:120])
            m = (g.group(1).split('.')[-1], [c.strip() for c in g.group(2).split(',')])
            self.stmt_meta[stmt.query_id] = m
        return m

    def _submit(self, stmt, params):
        while len(self.inflight) >= self.window:
            self._drain_one()
        self.inflight.append((self.s.execute_async(stmt, params), stmt, params))

    def _drain_one(self):
        fut, stmt, params = self.inflight.popleft()
        try:
            fut.result()
        except Exception as exc:                      # idempotent retry: same statement and values
            self._retry(stmt, params, exc)

    def _retry(self, stmt, params, exc):
        name = type(exc).__name__
        if name not in self.retry['retryable']:
            raise
        for i, wait in enumerate(self.retry['backoff_s']):
            self.retries[name] += 1; time.sleep(wait)
            try:
                self.s.execute(stmt, params); return
            except Exception as e2:                   # noqa: PERF203
                if type(e2).__name__ not in self.retry['retryable']:
                    raise
                exc = e2
        raise RuntimeError(f'write failed after {len(self.retry["backoff_s"])} retries: {exc!r}')

    def flush(self):
        while self.inflight:
            self._drain_one()

    def stats(self):
        return {'writes': dict(self.writes), 'digest': {k: format(v, 'x') for k, v in self.digest.items()},
                'retries': dict(self.retries), 'skipped_ddl': len(self.skipped_ddl),
                'columns': {t: c for t, c in self.stmt_meta.values()}}


# ------------------------------------------------------------------------------------------------ benchmark contexts
class Bench:
    """Frozen inputs per benchmark (imported once per process)."""

    def __init__(self, bench):
        self.bench = bench
        getattr(self, '_init_' + bench)()

    # ---------------- IoT
    def _init_iot(self):
        sys.path.insert(0, str(C.STEP4)); sys.path.insert(0, str(C.STEP4 / 'benchmark'))
        R = importlib.import_module('run_iot')
        self.R, self.M = R, R.M
        rows, _pilot, self.catalog, self.covers, self.oracle, self.policy = R.M.load_inputs()
        self.s0_rows = rows
        self.sensors = sorted({r['sensor_name'] for r in rows})
        vs, _ = R.variants()
        self.variants = [v for v in vs if v['kind'] != 'aa_replica' and v['label'] != 'BASELINE_Q8_OPTIMIZED']   # Q8 shares 'reference'
        from iot_pipeline.stage9 import _materialize
        from iot_pipeline.reference_baseline import table_ddl
        from v4_rev2.runtime_helpers import load_wide
        self._materialize, self.table_ddl, self.load_wide = _materialize, table_ddl, load_wide
        sys.path.insert(0, str(C.TSDB / 'step03_datasets'))
        self.L3 = importlib.import_module('lib_step03')

    def iot_units(self, scale):
        return [f'd_{i}' for i in range(C.CFG['scales']['iot'][scale]['devices'])]

    def iot_rows(self, scale, device):
        nd = C.DATA / f'iot/{scale}/dataset/native_data' if scale != 'S0' else None
        if scale == 'S0':
            return [r for r in self.s0_rows if r['device_id'] == device]
        return [{'device_id': d, 'sensor_name': s, 'timestamp': t, 'value_double': v} for d, s, t, v in self.L3.iot_stream(nd, [device])]

    def iot_load_unit(self, proxy, v, scale, device, first):
        rows = self.iot_rows(scale, device)
        if v['kind'] == 'baseline':
            if first:
                proxy.execute(self.table_ddl(self.sensors))
            return self.load_wide(proxy, rows, self.sensors, 'iot_reference_table', False)
        return sum(self._materialize(proxy, self.covers[v['base']], rows, self.sensors, self.policy).values())

    # ---------------- TSBS
    def _init_tsbs(self):
        TS = REPO / 'tsbs/v2_protocolo_v1'
        for p in (TS / 'frozen_design', REPO / 'methodology/protocolo_v1', TS / 'tsbs_v1'):
            sys.path.insert(0, str(p))
        self.M = importlib.import_module('measure'); F2 = importlib.import_module('freeze')
        from methodology.tsbs.stage9.dataset import load_cpu_dataset
        self.load_cpu_dataset = load_cpu_dataset
        v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
        self.variants = [v for v in v3['variants'] if v['kind'] in ('cover', 'baseline')]
        _d, self.plans, self.writes = F2.design_objects()        # validates the frozen design snapshot
        self.deps = {v['deployment_id']: {'deployment_id': v['deployment_id'], 'candidate_ids': v['candidates'], 'v3_routes': v['v3_routes']}
                     for v in self.variants if v['kind'] == 'cover'}
        self.global_tables = {p['table_name']: p for p in self.writes.values() if p['candidate_id'] == 'ts5_global_max_minute'}

    def tsbs_units(self, scale):
        return list(range(C.CFG['scales']['tsbs'][scale]['hosts'] // C.CFG['tsbs_shard_hosts']))

    def tsbs_load_unit(self, proxy, v, scale, shard, first):
        ds = self.load_cpu_dataset(C.TMP / f'tsbs_shards/shard_{shard:04d}.txt.gz', max_observations=50000)
        res = self.M.load_variant(proxy, proxy.keyspace_target, v, self.deps, self.writes, ds, lambda **k: None)
        return res['physical_writes']

    # ---------------- TPCx
    def _init_tpcx(self):
        v2 = REPO / 'tpcx_iot/v2_protocolo_v1'
        for p in (v2 / 'frozen_design', v2 / 'tpcx_v1', REPO / 'methodology/protocolo_v1'):
            sys.path.insert(0, str(p))
        self.M = importlib.import_module('measure')
        from methodology.tpcx_iot.stage9 import experiment as X
        from methodology.tpcx_iot.stage6.materializer import normalize_event
        self.X, self.normalize_event = X, normalize_event
        self.comp, self.reads, self.writes, self.ddl = self.M.designs()
        reg = json.loads((C.STEP5 / 'benchmark/tpcx/run1_HARNESS_REGISTRATION.json').read_text())
        self.variants = [v for v in reg['variants'] if v['kind'] in ('cover', 'baseline')]

    def tpcx_units(self, scale, phase):
        w = C.CFG['tpcx_workload']
        lo, hi = (0, w['seed_steps']) if phase == 'seed' else (w['seed_steps'], w['seed_steps'] + w['dynamic_steps'])
        return [(a, min(a + 10, hi)) for a in range(lo, hi, 10)]

    def tpcx_events(self, scale, lo, hi):
        """Stream Step 3 events of steps [lo, hi); every event is re-normalized by the frozen normalize_event, which
        checks the file's event_id against the deterministic UUID of the frozen source_record_id."""
        w = C.CFG['tpcx_workload']; base = self.X.BASE_MS
        with gzip.open(C.DATA / f'tpcx/{scale}/dataset/tpcx_events.csv.gz', 'rt', newline='') as f:
            for r in csv.DictReader(f):
                step = (int(r['event_ts']) - base) // w['tick_ms']
                if step < lo:
                    continue
                if step >= hi:
                    break                                     # file is step-major (Step 3 tpcx_write)
                # source_record_id is rebuilt with the frozen generator rule (research:<station>:<sensor>:<step>);
                # normalize_event raises if the file's event_id differs from the deterministic UUID of that id.
                sid = f"research:{int(r['driver_system_id'][2:])}:{int(r['sensor_name'].split('_')[1])}:{step}"
                e = self.normalize_event({'driver_system_id': r['driver_system_id'], 'sensor_name': r['sensor_name'],
                                          'event_ts': int(r['event_ts']), 'sensor_reading': float(r['sensor_reading']),
                                          'padding': r['padding'], 'event_id': r['event_id'], 'source_record_id': sid})
                yield e

    def tpcx_load_unit(self, proxy, v, scale, unit, first):
        h = self.comp[v['deployment_id']]
        client = type('ClientProxy', (), {})(); client.session = proxy; client.prepared = {}

        def get_prepared(cql):                                # same caching as CassandraClient.get_prepared
            if cql not in client.prepared:
                client.prepared[cql] = proxy.prepare(cql)
            return client.prepared[cql]
        client.get_prepared = get_prepared
        n = 0
        for e in self.tpcx_events(scale, *unit):
            for t in h['tables']:                             # same order as persist_all: each event to every table
                self.X.CassandraClient.execute_write(client, self.writes[t], e); n += 1
        return n


# ------------------------------------------------------------------------------------------------ worker process
def _connect(log_dir, keyspace):
    sys.path.insert(0, str(C.STEP5))
    KE = importlib.import_module('cluster_env')
    KE.patch_driver(log_dir)                                  # 3 nodes, token-aware DC-aware, LOCAL_QUORUM, NTS dc1:3 rewrite
    from cassandra.cluster import Cluster
    cl = Cluster(['127.0.0.1'])                               # contact points replaced by the adapter
    s = cl.connect()
    s.default_timeout = 30                                    # mapped onto the default profile (adapter)
    if keyspace:
        s.set_keyspace(keyspace)
    return cl, s


class GlobalMax:
    """Exact merge for ts5_global_max_minute: key -> row with the largest max_value."""

    def __init__(self, plan):
        self.plan, self.rows = plan, {}

    def __call__(self, cols, params):
        row = dict(zip(cols, params)); key = tuple(row[c] for c in cols if c != 'max_value')
        old = self.rows.get(key)
        if old is None or row['max_value'] > old['max_value']:
            self.rows[key] = row


def worker(bench, v, scale, units, keyspace, log_dir, cpu, phase, q, flag=None):
    try:
        os.sched_setaffinity(0, {cpu})
        B = Bench(bench); cl, s = _connect(log_dir, keyspace)
        L = C.CFG['loader']; gm = {t: GlobalMax(p) for t, p in getattr(B, 'global_tables', {}).items()}
        px = AsyncProxy(s, 'worker', L['inflight_per_worker'], L['retry'], divert=gm)
        px.types = column_types(s, keyspace); px.keyspace_target = keyspace
        t0 = time.time(); n = 0
        for u in units:
            if flag:
                C.check_abort_flag(flag)                      # monitor abort: stop between units
            n += getattr(B, f'{bench}_load_unit')(px, v, scale, u, False)
        px.flush()
        q.put({'ok': True, 'cpu': cpu, 'units': len(units), 'frozen_writes': n, **px.stats(), 'seconds': time.time() - t0,
               'global_rows': {t: list(g.rows.values()) for t, g in gm.items()},
               'maxrss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
        cl.shutdown()
    except BaseException as exc:                              # noqa: BLE001
        q.put({'ok': False, 'cpu': cpu, 'error': repr(exc), 'traceback': traceback.format_exc()})


def workers_for(scale):
    """Loader parallelism: frozen default (4 processes, CPUs 8-11) unless a declared per-scale amendment exists."""
    L = C.CFG['loader']; o = L.get('by_scale', {}).get(scale, {})
    return {'workers': o.get('workers', L['workers']), 'worker_cpus': o.get('worker_cpus', L['worker_cpus'])}


def collect(q, procs, poll=5.0):
    """Gather one result per worker; a worker that dies without reporting raises instead of blocking forever."""
    import queue
    results = []
    while len(results) < len(procs):
        try:
            results.append(q.get(timeout=poll))
        except queue.Empty:
            dead = [p for p in procs if not p.is_alive() and p.exitcode not in (0, None)]
            if dead and len(results) + sum(1 for p in procs if p.is_alive()) < len(procs):
                raise RuntimeError(f'worker process died without reporting (exitcodes {[p.exitcode for p in dead]})')
    for p in procs:
        p.join()
    return results


def load_deployment(bench, v, scale, keyspace, log_dir, phase=None, create=True, flag=None):
    """Parent: create keyspace + DDL through the frozen code on the first unit, then fan out the remaining units."""
    B = Bench(bench); L = C.CFG['loader']
    units = B.tpcx_units(scale, phase) if bench == 'tpcx' else getattr(B, f'{bench}_units')(scale)
    cl, s = _connect(log_dir, None)
    t0 = time.time()
    gm = {t: GlobalMax(p) for t, p in getattr(B, 'global_tables', {}).items()}
    if create:
        if list(s.execute('SELECT keyspace_name FROM system_schema.keyspaces WHERE keyspace_name=%s', (keyspace,))):
            raise FileExistsError('keyspace exists ' + keyspace)
        px = AsyncProxy(s, 'first', L['inflight_per_worker'], L['retry'], divert=gm); px.keyspace_target = keyspace
        if bench == 'tpcx':
            B.M.create_keyspace(type('C', (), {'session': px})(), keyspace, B.comp[v['deployment_id']], B.ddl)
        elif bench == 'iot':
            s.execute(f"CREATE KEYSPACE {keyspace} WITH replication = {{'class':'SimpleStrategy','replication_factor':1}}")
            px.set_keyspace(keyspace)
        first_units, rest = units[:1], units[1:]
        n0 = sum(getattr(B, f'{bench}_load_unit')(px, v, scale, u, True) for u in first_units)
        px.flush(); first = px.stats(); first['frozen_writes'] = n0
    else:
        s.set_keyspace(keyspace); rest = units; first = {'writes': {}, 'digest': {}, 'retries': {}, 'frozen_writes': 0}
    cl.shutdown()
    ctx = mp.get_context('spawn'); q = ctx.Queue(); procs = []
    W = workers_for(scale)
    chunks = [rest[i::W['workers']] for i in range(W['workers'])]
    for cpu, ch in zip(W['worker_cpus'], chunks):
        if ch:
            p = ctx.Process(target=worker, args=(bench, v, scale, ch, keyspace, str(log_dir), cpu, phase, q, flag)); p.start(); procs.append(p)
    results = collect(q, procs)
    bad = [r for r in results if not r['ok']]
    if bad:
        raise RuntimeError('worker failed: ' + bad[0]['error'] + '\n' + bad[0].get('traceback', '')[-2000:])
    # merge global-max partials and write them once through a parent proxy
    allrows = collections.defaultdict(dict)
    for r in results + [{'global_rows': {t: list(g.rows.values()) for t, g in gm.items()}}]:
        for t, rows in r.get('global_rows', {}).items():
            plan = B.global_tables[t]
            for row in rows:
                key = tuple(row[c] for c in plan['column_order'] if c != 'max_value')
                if key not in allrows[t] or row['max_value'] > allrows[t][key]['max_value']:
                    allrows[t][key] = row
    tot = {'writes': collections.Counter(first['writes']), 'digest': collections.Counter(), 'retries': collections.Counter(first['retries'])}
    for t, h in first['digest'].items():
        tot['digest'][t] = int(h, 16)
    if allrows:
        cl, s = _connect(log_dir, keyspace)
        px = AsyncProxy(s, 'worker', L['inflight_per_worker'], L['retry']); px.types = column_types(s, keyspace)
        from methodology.tsbs.stage6.cassandra_executor import ExperimentalCassandraExecutor
        ex = ExperimentalCassandraExecutor(px, list(B.writes.values()), expected_keyspace=keyspace)   # frozen typing + plan checks
        for t, rows in allrows.items():
            plan = B.global_tables[t]
            ex.execute_mutations(({'candidate_id': plan['candidate_id'], 'table_name': t, 'operation': 'UPSERT', 'cql': plan['write_cql'],
                                   'parameters': [row[c] for c in plan['column_order']]} for row in rows.values()), allow_experimental_writes=True)
        px.flush(); g = px.stats(); cl.shutdown()
        for t, c in g['writes'].items():
            tot['writes'][t] += c; tot['digest'][t] = (tot['digest'][t] + int(g['digest'][t], 16)) % MOD
    for r in results:
        for t, c in r['writes'].items():
            tot['writes'][t] += c
        for t, h in r['digest'].items():
            tot['digest'][t] = (tot['digest'][t] + int(h, 16)) % MOD
        for k, c in r['retries'].items():
            tot['retries'][k] += c
    cols = dict(first.get('columns', {}))
    for r in results:
        cols.update(r.get('columns', {}))
    for t in allrows:
        cols[t] = list(B.global_tables[t]['column_order'])
    return {'keyspace': keyspace, 'units': len(units), 'seconds': round(time.time() - t0, 2), 'columns_per_table': cols,
            'frozen_writes_reported': first['frozen_writes'] + sum(r['frozen_writes'] for r in results),
            'writes_per_table': dict(tot['writes']), 'digest_per_table': {t: format(v, 'x') for t, v in tot['digest'].items()},
            'retries': dict(tot['retries']), 'global_merged_rows': {t: len(r) for t, r in allrows.items()},
            'client_peak_rss_bytes_per_worker': [r['maxrss_bytes'] for r in results],
            'worker_seconds': [round(r['seconds'], 1) for r in results], 'loader_workers': workers_for(scale)}
