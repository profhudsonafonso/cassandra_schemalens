"""TPCX-DL-1.1 core (identical to 1.0 except the version labels): logical read deadline (D1), statuses and capped metrics, batched outbox (D5), paginated audit.

Nothing here modifies the frozen code; frozen functions are imported and reused (bind_read_requests, merge_read_results,
expected_rows_from_watermark, events, physical_row, DurableOutbox, normalize_event).

Deadline semantics (D1, spec SchemaLens_novo_protocolo_TPCx_TSBS.md Section 6):
  * one logical query = the whole QueryPlan of one read probe: bind -> every CQL request -> every driver page -> row
    materialisation -> frozen merge (client-side work). t0 is taken exactly where the frozen timed_read takes it.
  * monotonic clock (time.perf_counter_ns); remaining budget recomputed BEFORE every request and every page fetch; the
    driver wait of each request/page is capped at the remaining budget; no request/page is started after the deadline.
  * if the deadline is reached (before or during an operation, or the completed answer arrives after T) the status is
    'timeout' and the observation is right-censored at T: its latency is NOT recorded as a completed latency.
  * outstanding driver futures are drained AFTER the logical stop; drain time is recorded separately (not latency).
  * errors raised by the driver/server before the deadline -> 'error'; wrong answers -> 'incorrect' (validated outside
    the timed interval against the frozen closed-form oracle); infrastructure failures -> 'infra_failure'.
The deadline never limits ingestion (the writer always executes the full planned workload).
"""
from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

PROTOCOL_VERSION = 'TPCX-DL-1.1'
DEVIATION_IDS = 'D1;D2*;D4;D5;D6;D7;D11;D12;D13'
STATUSES = ('completed_correct', 'timeout', 'error', 'incorrect', 'infra_failure')


class LogicalDeadlineExceeded(Exception):
    pass


@dataclass
class Deadline:
    seconds: float
    t0_ns: int = field(default_factory=time.perf_counter_ns)

    @property
    def end_ns(self) -> int:
        return self.t0_ns + int(self.seconds * 1e9)

    def remaining(self) -> float:
        return (self.end_ns - time.perf_counter_ns()) / 1e9

    def check(self) -> float:
        rem = self.remaining()
        if rem <= 0:
            raise LogicalDeadlineExceeded()
        return rem


def _is_timeout_exc(exc) -> bool:
    name = type(exc).__name__
    return name in ('OperationTimedOut', 'ReadTimeout', 'Timeout', 'TimeoutError')


def read_probe_dl(client, read_plan: dict, probe: dict, stations: list[str], dl: Deadline, trace: dict):
    """Deadline-bounded twin of stage9 CassandraClient.read_probe (same binds, same prepared CQL, same paging and row
    materialisation, same frozen merge). Returns (merged, durations_ms, n_requests). trace collects requests/pages/
    outstanding futures for the drain step."""
    from methodology.tpcx_iot.stage5.runtime import bind_read_requests, merge_read_results
    reqs = bind_read_requests(read_plan, sensor_name=probe['sensor_name'], recent=probe['recent'], historical=probe['historical'],
                              stations=stations, complete_station_roster=True, roster_provenance='FULL_SYNTHETIC_GENERATOR_STATION_ROSTER')
    prepared = client.get_prepared(read_plan['read_cql'])
    batches, durations = [], []
    trace.setdefault('requests_started', 0); trace.setdefault('pages', 0); trace['n_requests_planned'] = len(reqs)
    for req in reqs:
        rem = dl.check()                                         # nothing new after the deadline
        t0 = time.perf_counter_ns()
        trace['requests_started'] += 1
        fut = client.session.execute_async(prepared, tuple(req['params']), timeout=rem)
        trace['outstanding'] = fut
        try:
            rs = fut.result()
        except Exception as exc:                                 # noqa: BLE001
            if _is_timeout_exc(exc) and dl.remaining() <= 0.002:
                raise LogicalDeadlineExceeded() from exc
            raise
        rows = [dict(r._asdict()) for r in rs.current_rows]
        trace['pages'] += 1
        while rs.has_more_pages:                                 # every page, each one bounded by the remaining budget
            rem = dl.check()
            rs.response_future.timeout = rem
            try:
                rs.fetch_next_page()
            except Exception as exc:                             # noqa: BLE001
                if _is_timeout_exc(exc) and dl.remaining() <= 0.002:
                    raise LogicalDeadlineExceeded() from exc
                raise
            trace['pages'] += 1
            rows.extend(dict(r._asdict()) for r in rs.current_rows)
        trace['outstanding'] = None
        durations.append((time.perf_counter_ns() - t0) / 1e6)
        batches.append((req, rows))
        dl.check()                                               # client-side work also consumes the budget
    merged = merge_read_results(read_plan, batches, sensor_name=probe['sensor_name'], recent=probe['recent'], historical=probe['historical'])
    return merged, durations, len(reqs)


def drain(trace: dict, max_wait_s: float = 30.0) -> float:
    """Wait for an outstanding driver future (if any) to settle; time spent is NOT part of the logical latency."""
    fut = trace.get('outstanding')
    if fut is None:
        return 0.0
    t0 = time.perf_counter_ns()
    try:
        fut.result(timeout=max_wait_s) if hasattr(fut, 'result') else None
    except Exception:                                            # noqa: BLE001
        pass
    return (time.perf_counter_ns() - t0) / 1e6


def timed_read_dl(client, plan, probe, W, deadline_s, oracle=None, reader=read_probe_dl):
    """Deadline twin of tpcx_v1.measure.timed_read: same t0/t1 placement, oracle check OUTSIDE the timed interval.
    Never raises on timeout/error/incorrect: returns the status (the campaign decides what an 'incorrect' means: P2)."""
    from methodology.tpcx_iot.stage91.experiment import expected_rows_from_watermark
    stations = [f'ST{x:03}' for x in range(W['stations'])]
    trace = {}
    dl = Deadline(deadline_s)
    t0 = dl.t0_ns
    status, err, observed, ncql = None, '', None, None
    try:
        observed, _, ncql = reader(client, plan, probe, stations, dl, trace)
        el_ns = time.perf_counter_ns() - t0
        status = 'completed' if el_ns <= dl.seconds * 1e9 else 'timeout'   # answer after T is censored
    except LogicalDeadlineExceeded:
        el_ns = time.perf_counter_ns() - t0; status = 'timeout'
    except Exception as exc:                                     # noqa: BLE001
        el_ns = time.perf_counter_ns() - t0; status = 'error'; err = f'{type(exc).__name__}: {exc}'[:300]
    done = time.perf_counter_ns()
    drain_ms = drain(trace) if status in ('timeout', 'error') else 0.0
    oracle_ok = None
    if status == 'completed':
        expected = (oracle or expected_rows_from_watermark)(probe, stations=W['stations'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
        oracle_ok = observed == expected
        status = 'completed_correct' if oracle_ok else 'incorrect'
    el_ms = el_ns / 1e6; T_ms = deadline_s * 1000
    return {'query_index': probe['logical_query_index'], 'status': status,
            'latency_ms': round(el_ms, 6) if status in ('completed_correct', 'incorrect') else '',
            'elapsed_at_stop_ms': round(el_ms, 6), 'capped_latency_ms': round(min(el_ms, T_ms) if status != 'timeout' else T_ms, 6),
            'deadline_ms': T_ms, 'drain_ms': round(drain_ms, 3), 'cql_requests': ncql if ncql is not None else trace.get('n_requests_planned', ''),
            'cql_requests_started': trace.get('requests_started', 0), 'pages': trace.get('pages', 0),
            'result_rows': len(observed) if observed is not None else '', 'watermark_step': probe['watermark_step'],
            'completed_ns': done, 'oracle_ok': oracle_ok, 'error': err}


# --------------------------------------------------------------------------------------------- capped metrics (Section 7)
def nearest_rank(values, p):
    v = sorted(values)
    return v[max(0, min(len(v) - 1, math.ceil(p / 100 * len(v)) - 1))] if v else None


def capped_metrics(rows: list[dict], deadline_ms: float) -> dict:
    """QCR/TR/error/incorrect rates over N submitted; CML = mean of min(t, T) over completed + timeout observations
    (errors/incorrect/infra excluded from CML by the predeclared policy and reported separately); capped quantiles with a
    flag when the quantile reaches T (true quantile not identified)."""
    n = len(rows)
    c = {s: sum(r['status'] == s for r in rows) for s in STATUSES}
    capped = [float(r['capped_latency_ms']) for r in rows if r['status'] in ('completed_correct', 'timeout')]
    out = {'N': n, **{f'n_{s}': c[s] for s in STATUSES},
           'QCR_pct': 100 * c['completed_correct'] / n if n else None, 'TR_pct': 100 * c['timeout'] / n if n else None,
           'error_pct': 100 * c['error'] / n if n else None, 'incorrect_pct': 100 * c['incorrect'] / n if n else None,
           'infra_failure_pct': 100 * c['infra_failure'] / n if n else None,
           'CML_ms': sum(capped) / len(capped) if capped else None}
    for p in (50, 95, 99):
        q = nearest_rank(capped, p)
        out[f'p{p}_capped_ms'] = q
        out[f'p{p}_censored'] = (q is not None and q >= deadline_ms)
    comp = [float(r['latency_ms']) for r in rows if r['status'] == 'completed_correct']
    out['mean_completed_only_ms'] = sum(comp) / len(comp) if comp else None    # conditional; never used alone for ranking
    return out


# --------------------------------------------------------------------------------------------- D5: batched outbox
class BatchedOutbox:
    """D5: same SQLite schema/content as stage9 DurableOutbox (events + applied), but one transaction per batch instead
    of one per event/ack. Cassandra mutations are NOT touched: callers execute exactly the frozen writes in the frozen
    order; only the client-side ledger bookkeeping is grouped. Durability: events of a step are durable before any write
    of that step (same invariant as persist_step); acks are committed after the step's writes."""

    def __init__(self, path: Path):
        from methodology.tpcx_iot.stage9.experiment import DurableOutbox
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.execute('PRAGMA journal_mode=WAL'); self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS applied(event_id TEXT NOT NULL,table_name TEXT NOT NULL,PRIMARY KEY(event_id,table_name))')
        self.db.commit()
        self._payload = DurableOutbox.payload

    def persist_many(self, evs):
        with self.db:
            for e in evs:
                uid = str(e['event_id']); p = self._payload(e)
                f = self.db.execute('SELECT payload FROM events WHERE event_id=?', (uid,)).fetchone()
                if f and f[0] != p:
                    raise ValueError('Conflicting physical event UUID in durable outbox')
                self.db.execute('INSERT OR IGNORE INTO events VALUES (?,?)', (uid, p))

    def acknowledge_many(self, pairs):
        with self.db:
            self.db.executemany('INSERT OR IGNORE INTO applied VALUES (?,?)', [(str(e['event_id']), t) for e, t in pairs])

    def unapplied_count(self, tables) -> int:
        """Same quantity as DurableOutbox.unapplied_count (events x tables without ack), computed in SQL."""
        n = 0
        for t in tables:
            n += self.db.execute('SELECT COUNT(*) FROM events e WHERE NOT EXISTS (SELECT 1 FROM applied a WHERE a.event_id=e.event_id AND a.table_name=?)', (t,)).fetchone()[0]
        return n

    def close(self):
        self.db.close()


def persist_step_batched(client, h, evs, write_plans, ledger: BatchedOutbox) -> int:
    """D5 twin of stage91.persist_step: identical execute_write calls in identical order (event-major, table-minor)."""
    ledger.persist_many(evs)
    done, pairs = 0, []
    for ev in evs:
        for t in h['tables']:
            client.execute_write(write_plans[t], ev)
            pairs.append((ev, t)); done += 1
    ledger.acknowledge_many(pairs)
    return done


def persist_all_batched(client, h, evs, write_plans, ledger: BatchedOutbox, batch=2000):
    """D5 twin of stage9.persist_all for the seed load (writes in source order, event-major/table-minor)."""
    t0 = time.perf_counter_ns(); done = 0
    for i in range(0, len(evs), batch):
        done += persist_step_batched(client, h, evs[i:i + batch], write_plans, ledger)
    if ledger.unapplied_count(h['tables']):
        raise RuntimeError('Projection maintenance incomplete')
    return done, (time.perf_counter_ns() - t0) / 1e9


# --------------------------------------------------------------------------------------------- audit with paginated count
FIELDS = ('driver_system_id', 'sensor_name', 'event_ts', 'event_id', 'sensor_reading', 'padding')


def _row_digest(values) -> int:
    return int.from_bytes(hashlib.sha256(repr(values).encode()).digest()[:16], 'big')


def expected_digest(stations, sensors, total_steps, tick_ms, pad_bytes):
    """Streaming multiset digest (sum of 128-bit row hashes mod 2^128) + count of the frozen generator's events."""
    from methodology.tpcx_iot.stage9.experiment import events
    acc = n = 0
    for step in range(total_steps):
        for e in events(stations=stations, sensors=sensors, steps=1, first_step=step, tick_ms=tick_ms, pad_bytes=pad_bytes):
            acc = (acc + _row_digest(tuple(e[k] for k in FIELDS))) % (1 << 128); n += 1
    return n, acc


def audit_paginated(client, h, *, stations, sensors, total_steps, tick_ms, pad_bytes, fetch_size=5000, timeout=120):
    """Full content audit of EVERY physical table at any scale: paginated scan (fetch_size rows per page), row count,
    duplicate-free event ids (exact via a set of ids) and order-free multiset digest compared with the frozen generator.
    Replaces COUNT(*) (count_all) and the <=50k-event audit_materialized_rows, which do not scale."""
    from cassandra.query import SimpleStatement
    n_exp, d_exp = expected_digest(stations, sensors, total_steps, tick_ms, pad_bytes)
    res = {}
    for table in h['tables']:
        st = SimpleStatement(f'SELECT {", ".join(FIELDS)} FROM {table}', fetch_size=fetch_size)
        acc = n = 0; ids = set(); t0 = time.perf_counter()
        for row in client.session.execute(st, timeout=timeout):
            v = tuple(getattr(row, k) for k in FIELDS)
            if v[3] in ids:
                raise AssertionError(f'Duplicate event UUID in {table}')
            ids.add(v[3]); n += 1; acc = (acc + _row_digest(v)) % (1 << 128)
        ok = n == n_exp and acc == d_exp
        res[table] = {'rows_counted_paginated': n, 'expected_rows': n_exp, 'multiset_digest': f'{acc:032x}',
                      'expected_digest': f'{d_exp:032x}', 'full_content_match': ok, 'seconds': round(time.perf_counter() - t0, 3)}
        if not ok:
            raise AssertionError(f'Full content mismatch {table}: rows {n}/{n_exp}, digest equal={acc == d_exp}')
    return {'status': 'PASS_ALL_RECORDS_ALL_PHYSICAL_TABLES_PAGINATED', 'expected_records': n_exp, 'tables': res}


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


class PhaseTimer:
    """Wall-clock seconds per named phase of one run (campaign duration accounting)."""

    def __init__(self):
        self.t = {}; self._cur = None; self._t0 = None

    def __call__(self, name):
        self._stop(); self._cur = name; self._t0 = time.perf_counter(); return self

    def _stop(self):
        if self._cur:
            self.t[self._cur] = round(self.t.get(self._cur, 0) + time.perf_counter() - self._t0, 3)
        self._cur = None

    def done(self):
        self._stop(); return dict(self.t)


def sha256_file_gz_content(p) -> str:
    """sha256 of the DECOMPRESSED content of a .gz (proves the compressed outbox is lossless before the original goes)."""
    import gzip
    h = hashlib.sha256()
    with gzip.open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()
