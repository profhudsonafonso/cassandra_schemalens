"""D1 - logical deadline over the WHOLE TSBS QueryPlan (TSBS-DL-1.0).

One `Budget` per logical query: monotonic clock, started immediately before binding the QueryPlan, shared by every
CQL statement, every page, the driver retries (inside each request future) and the client-side processing. Before each
statement and each page the remaining time is recomputed; nothing new is submitted after the deadline; each driver
request receives `timeout = remaining` (the driver timeout covers its internal retries). Client processing
(execute_mock_rows) cannot be interrupted: if it ends after the deadline the query is a timeout and the overrun is
recorded off the logical latency. After a timeout or error the executor drains outstanding work (client in-flight
requests, then server ReadStage) OFF the logical latency.

Statuses (separate, never merged): completed (provisional, validated after the window -> completed_correct | incorrect),
timeout (deadline reached), error (server/driver error before the deadline), infra_failure (no host / connection).
The paging, request order, statements, consistency and row format are those of the frozen executor
(tsbs_v1/measure.py Session.fetch / baseline_fetch and step04 run_tsbs.run_query); only the deadline is added.
"""
from __future__ import annotations

import time
from datetime import date, timedelta

DEFAULT_FETCH_SIZE = 5000          # driver default used by the frozen harness (auto-paging); kept identical


class LogicalDeadlineExceeded(Exception):
    pass


class Budget:
    def __init__(self, seconds, clock=time.monotonic):
        self.T = float(seconds); self.clock = clock; self.start = clock(); self.deadline = self.start + self.T
        self.statements = 0; self.pages = 0

    def remaining(self):
        return self.deadline - self.clock()

    def elapsed(self):
        return self.clock() - self.start

    def check(self):
        if self.clock() >= self.deadline:
            raise LogicalDeadlineExceeded()


def classify_exception(exc, budget):
    """-> 'timeout' | 'error' | 'infra_failure'."""
    name = type(exc).__name__
    if isinstance(exc, LogicalDeadlineExceeded):
        return 'timeout'
    if name == 'OperationTimedOut':
        # client-side request timeout; it is the logical deadline when the budget is exhausted (timeout = remaining)
        return 'timeout' if budget.remaining() <= 0.05 else 'error'
    if name in ('NoHostAvailable', 'ConnectionException', 'ConnectionShutdown', 'ConnectionBusy'):
        return 'infra_failure'
    return 'error'


def _to_date(v):
    return date.fromisoformat(v) if isinstance(v, str) and len(v) == 10 and v[4:5] == '-' and v[7:8] == '-' else v


class DLSession:
    """Deadline-aware twin of tsbs_v1.measure.Session: same prepared statements, same parameter conversion, same rows."""

    def __init__(self, session, keyspace, fetch_size=DEFAULT_FETCH_SIZE):
        self.session = session; self.keyspace = keyspace; self.prepared = {}; self.fetch_size = fetch_size

    def prepare(self, cql):
        if cql not in self.prepared:
            ps = self.session.prepare(cql); ps.fetch_size = self.fetch_size; self.prepared[cql] = ps
        return self.prepared[cql]

    def exec_rows(self, cql, params, budget):
        budget.check()
        stmt = self.prepare(cql); vals = tuple(_to_date(v) for v in params)
        bound = stmt.bind(vals); rows = []; paging_state = None
        budget.statements += 1
        while True:
            rem = budget.remaining()
            if rem <= 0:
                raise LogicalDeadlineExceeded()
            fut = self.session.execute_async(bound, timeout=rem, paging_state=paging_state)
            rs = fut.result()
            budget.pages += 1
            rows.extend(rs.current_rows)
            paging_state = rs.paging_state
            if not paging_state:
                return rows
            budget.check()

    def fetch(self, req, budget):
        return [r._asdict() for r in self.exec_rows(req['cql'], req['parameters'], budget)]


def baseline_fetch_dl(sess, req, series_ids, start_ns, end_ns, budget, NS_DAY=86_400_000_000_000):
    """tsbs_v1.measure.baseline_fetch with the deadline: identical partition walk and statements."""
    host, metric = req['hostname'], req['metric_name']; values = req['parameters']
    if 'LIMIT 1' in req['cql']:
        lo, hi = start_ns, end_ns
    elif len(values) == 3:
        lo, hi = start_ns, values[2]
    else:
        lo, hi = values[-2:]
    out = []
    for idx in range(lo // NS_DAY, (hi - 1) // NS_DAY + 1):
        budget.check()
        day = (date(1970, 1, 1) + timedelta(days=idx)).isoformat()
        s = series_ids.get((host, metric, day))
        if s:
            out.extend(r._asdict() for r in sess.exec_rows('SELECT timestamp_ns,value FROM baseline_series_bigint WHERE series_id=? AND timestamp_ns >=? AND timestamp_ns <?',
                                                           [s, lo, hi], budget))
    return out


def run_query_dl(sess, dep, inst, plans, meta, interval_s, baseline, budget, bind_read_requests, execute_mock_rows):
    """One logical query under `budget`. Returns (result, n_requests, route). Raises on deadline/error (caller classifies)."""
    if baseline:
        plan = plans[f"{inst['query_id']}__ts0_metric_raw"]; route = 'BASELINE_TS0_PLAN'
        end = meta['last_ns'] + interval_s * 1_000_000_000
        fetcher = lambda r: baseline_fetch_dl(sess, r, meta['series_ids'], meta['start_ns'], end, budget)
    else:
        pid = dep['v3_routes'][inst['instance_key']]; plan = plans[pid]; route = pid
        fetcher = lambda r: sess.fetch(r, budget)
    reqs = bind_read_requests(plan, **inst['params'])
    pairs = []
    for r in reqs:
        budget.check()
        pairs.append((r, fetcher(r)))
    budget.check()
    return execute_mock_rows(plan, pairs), len(reqs), route


def timed_query(sess, dep, inst, plans, meta, interval_s, baseline, T, bind_read_requests, execute_mock_rows, clock=time.monotonic):
    """Execute and time one logical query. Returns a record (status, elapsed_s, capped_s, result or None, ...).
    Latency boundaries: Budget start .. result ready (or exception); classification and draining happen after."""
    budget = Budget(T, clock)
    res = None; n = None; route = None; status = 'completed'; err = None
    try:
        res, n, route = run_query_dl(sess, dep, inst, plans, meta, interval_s, baseline, budget, bind_read_requests, execute_mock_rows)
        elapsed = budget.elapsed()
        if elapsed > T:                        # CPU-bound processing finished after the deadline: censored, answer discarded
            status = 'timeout'; err = 'deadline exceeded during client processing'; res = None
    except BaseException as exc:               # noqa: BLE001
        elapsed = budget.elapsed()
        if isinstance(exc, KeyboardInterrupt):
            raise
        status = classify_exception(exc, budget); err = f'{type(exc).__name__}: {str(exc)[:300]}'
        if status == 'timeout':
            elapsed = max(elapsed, T)
    capped = min(elapsed, T)
    return {'status': status, 'elapsed_s': elapsed, 'capped_s': capped, 'censored': status == 'timeout',
            'overrun_s': max(0.0, elapsed - T) if status == 'timeout' else 0.0, 'error': err, 'cql_statements': budget.statements,
            'pages': budget.pages, 'cql_requests': n, 'route': route, 'result': res}


def drain(session, nodes_readstage=None, max_wait=120.0, poll=0.25, settle=0.5, clock=time.monotonic, sleep=time.sleep):
    """Wait until the client has no in-flight request on any host pool, then (optionally) until every node reports
    ReadStage active = pending = 0. Returns seconds spent (recorded OFF the logical latency) and the final state."""
    t0 = clock(); state = {'client_inflight_zero': False, 'server_readstage_idle': None}
    while clock() - t0 < max_wait:
        try:
            ps = session.get_pool_state() or {}
            infl = sum(sum(v.get('in_flights', []) or [0]) for v in ps.values())
        except Exception:                      # noqa: BLE001  pool introspection failure is recorded, not fatal
            infl = 0
        if infl == 0:
            state['client_inflight_zero'] = True; break
        sleep(poll)
    if nodes_readstage is not None:
        while clock() - t0 < max_wait:
            idle = nodes_readstage()
            if idle:
                state['server_readstage_idle'] = True; break
            state['server_readstage_idle'] = False; sleep(1.0)
    sleep(settle)
    state['seconds'] = round(clock() - t0, 3)
    return state
