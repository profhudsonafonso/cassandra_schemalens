"""Offline unit tests for TPCX-DL-1.1 (1.0 tests + the 6 viable deployments added in 1.1) (fake Cassandra session; frozen plans, generator, oracle and merge).

    python -B -m pytest -q tests/test_unit_dl.py
"""
import json
import sqlite3
import sys
import threading
import time
from collections import namedtuple
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import env_setup as ES  # noqa: E402,F401  (paths only; setup() not called: no cluster needed)
import dl_core as D  # noqa: E402

from methodology.tpcx_iot.stage9.experiment import BASE_MS, DurableOutbox, events, persist_all  # noqa: E402
from methodology.tpcx_iot.stage91.experiment import expected_rows_from_watermark, make_probe, persist_step, schedule_by_step  # noqa: E402

CAPSULE = Path('/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/inbox/capsule/schemalens_env_capsule')
Row = namedtuple('Row', 'driver_system_id sensor_name event_ts event_id sensor_reading padding')


def plans():
    import importlib
    M = importlib.import_module('measure')
    comp, reads, writes, ddl = M.designs()
    return comp, reads, writes


class FakeFuture:
    def __init__(self, fn, delay, fail=None):
        self.delay, self.fn, self.fail, self.timeout = delay, fn, fail, None
        self.t_start = time.perf_counter()

    def result(self, timeout=None):
        wait = self.delay - (time.perf_counter() - self.t_start)
        cap = self.timeout if self.timeout is not None else 1e9
        if wait > cap:
            time.sleep(max(cap, 0)); raise type('OperationTimedOut', (Exception,), {})('client timeout')
        if wait > 0:
            time.sleep(wait)
        if self.fail:
            raise self.fail
        return self.fn()


class FakeRS:
    def __init__(self, rows, page, session):
        self.rows, self.page, self.i, self.session = rows, page, 0, session
        self.current_rows = rows[:page]; self.i = page
        self.response_future = type('RF', (), {'timeout': None})()

    @property
    def has_more_pages(self):
        return self.i < len(self.rows)

    def fetch_next_page(self):
        self.session.page_timeouts.append(self.response_future.timeout)
        if self.session.page_delay > (self.response_future.timeout or 1e9):
            time.sleep(self.response_future.timeout); raise type('OperationTimedOut', (Exception,), {})('page timeout')
        time.sleep(self.session.page_delay)
        self.current_rows = self.rows[self.i:self.i + self.page]; self.i += self.page


class FakeSession:
    """Answers the frozen read CQL from the frozen generator (data committed up to `max_step`)."""

    def __init__(self, stations, sensors, max_step, delay=0.0, page=5000, page_delay=0.0, fail_at=None, corrupt=False):
        self.stations, self.sensors, self.max_step, self.delay = stations, sensors, max_step, delay
        self.page, self.page_delay, self.fail_at, self.corrupt = page, page_delay, fail_at, corrupt
        self.calls, self.starts, self.timeouts, self.page_timeouts = 0, [], [], []

    def rows_for(self, cql, params):
        station = params[0] if 'driver_system_id = ?' in cql else None
        sensor = params[1] if station is not None else params[0]
        start, end = params[-2], params[-1]
        bucket = params[-3] if 'bucket_start_ms' in cql else None
        bsec = 3600 if '3600s' in cql else (60 if '60s' in cql else None)
        out = []
        lo = max(0, -(-(start - BASE_MS) // 1000)); hi = min(self.max_step, (end - BASE_MS) // 1000)
        for step in range(lo, hi + 1):
            for e in events(stations=self.stations, sensors=self.sensors, steps=1, first_step=step):
                if e['sensor_name'] != sensor or (station is not None and e['driver_system_id'] != station):
                    continue
                if bucket is not None and (e['event_ts'] // (bsec * 1000)) * bsec * 1000 != bucket:
                    continue
                v = e['sensor_reading'] + (0.5 if self.corrupt else 0)
                out.append(Row(e['driver_system_id'], e['sensor_name'], e['event_ts'], e['event_id'], v, e['padding']))
        return out

    def execute_async(self, prepared, params, timeout=None):
        self.calls += 1; self.starts.append(time.perf_counter()); self.timeouts.append(timeout)
        fail = RuntimeError('server error') if self.fail_at == self.calls else None
        f = FakeFuture(lambda: FakeRS(self.rows_for(prepared, params), self.page, self), self.delay, fail)
        f.timeout = timeout
        return f


class FakeClient:
    def __init__(self, session):
        self.session = session

    def get_prepared(self, cql):
        return cql


W0 = dict(stations=2, sensors=3, tick_ms=1000, pad_bytes=900)


def probe_at(step=200, j=7):
    return make_probe(step, j, sensors=3)


# --------------------------------------------------------------------------------------------- deadline semantics
@pytest.mark.parametrize('label', ['h_119222012d4e', 'h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw', 'h_6745757bf865', 'h_aba788b8e7b7', 'h_977291c72920', 'h_6276d5b68197', 'h_b4bea9150d2e', 'h_a9983e2318a9'])
def test_fast_reads_complete_identically(label):
    comp, reads, _ = plans(); plan = reads[comp[label]['route']['Q_READ_2_WINDOWS']['candidate_id']]
    p = probe_at(); s = FakeSession(2, 3, p['watermark_step'])
    r = D.timed_read_dl(FakeClient(s), plan, p, W0, 10.0)
    assert r['status'] == 'completed_correct' and r['oracle_ok'] is True and r['latency_ms'] != '' and r['drain_ms'] == 0
    assert r['result_rows'] == len(expected_rows_from_watermark(p, stations=2))


def test_deadline_only_changes_status_of_reads_that_exceed_it():
    comp, reads, _ = plans(); plan = reads[comp['h_119222012d4e']['route']['Q_READ_2_WINDOWS']['candidate_id']]   # 4 requests at S0
    p = probe_at()
    fast = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], delay=0.01)), plan, p, W0, 0.5)
    slow = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], delay=0.2)), plan, p, W0, 0.5)    # 4 x 0.2 s > 0.5 s
    ref = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], delay=0.01)), plan, p, W0, 1e6)
    assert fast['status'] == 'completed_correct' and fast['result_rows'] == ref['result_rows']
    assert slow['status'] == 'timeout' and slow['latency_ms'] == '' and slow['capped_latency_ms'] == 500.0 and slow['result_rows'] == ''
    assert slow['elapsed_at_stop_ms'] < 500 + 60          # stops at T (plus scheduling slack), never after the next request


def test_many_short_calls_exceed_deadline_and_nothing_starts_after_it():
    """The '1000 calls of 100 ms' case, scaled: 400 requests (h_1192 at S2, 200 stations) of 30 ms each = 12 s > T=1 s."""
    comp, reads, _ = plans(); plan = reads[comp['h_119222012d4e']['route']['Q_READ_2_WINDOWS']['candidate_id']]
    p = probe_at(); s = FakeSession(200, 3, p['watermark_step'], delay=0.03)
    W = dict(W0, stations=200)
    t0 = time.perf_counter()
    r = D.timed_read_dl(FakeClient(s), plan, p, W, 1.0)
    assert r['status'] == 'timeout' and r['cql_requests'] == 400
    assert 5 <= r['cql_requests_started'] <= 34           # <= 1 s / 30 ms (fake client CPU work also consumes the budget)
    assert max(s.starts) - t0 <= 1.0 + 0.01
    assert all(t is not None and t <= 1.0 for t in s.timeouts)    # each request capped at the remaining budget
    assert s.timeouts == sorted(s.timeouts, reverse=True)        # remaining budget recomputed before every request


def test_paging_is_bounded_and_complete():
    comp, reads, _ = plans(); plan = reads[comp['b_tpcx_logical_raw']['route']['Q_READ_2_WINDOWS']['candidate_id']]
    p = probe_at()
    whole = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], page=5000)), plan, p, W0, 10)
    s = FakeSession(2, 3, p['watermark_step'], page=3)
    paged = D.timed_read_dl(FakeClient(s), plan, p, W0, 10)
    assert paged['status'] == whole['status'] == 'completed_correct' and paged['result_rows'] == whole['result_rows'] and paged['pages'] > 2
    assert all(0 < t <= 10 for t in s.page_timeouts)
    s2 = FakeSession(2, 3, p['watermark_step'], page=3, page_delay=0.1)
    slow = D.timed_read_dl(FakeClient(s2), plan, p, W0, 0.35)
    assert slow['status'] == 'timeout'


def test_error_and_incorrect_are_not_timeouts():
    comp, reads, _ = plans(); plan = reads[comp['h_119222012d4e']['route']['Q_READ_2_WINDOWS']['candidate_id']]
    p = probe_at()
    e = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], fail_at=2)), plan, p, W0, 10)
    assert e['status'] == 'error' and 'server error' in e['error'] and e['latency_ms'] == ''
    bad = D.timed_read_dl(FakeClient(FakeSession(2, 3, p['watermark_step'], corrupt=True)), plan, p, W0, 10)
    assert bad['status'] == 'incorrect' and bad['oracle_ok'] is False


def test_drain_is_outside_latency():
    comp, reads, _ = plans(); plan = reads[comp['h_119222012d4e']['route']['Q_READ_2_WINDOWS']['candidate_id']]
    p = probe_at(); s = FakeSession(2, 3, p['watermark_step'], delay=0.3)
    r = D.timed_read_dl(FakeClient(s), plan, p, W0, 0.2)
    assert r['status'] == 'timeout' and r['capped_latency_ms'] == 200.0


# --------------------------------------------------------------------------------------------- capped metrics (spec Section 7)
def test_capped_metrics_spec_example():
    T = 30000
    A = [{'status': 'completed_correct', 'latency_ms': x, 'capped_latency_ms': x} for x in (1000, 2000, 3000, 4000, 5000)]
    B = [{'status': 'completed_correct', 'latency_ms': 1000, 'capped_latency_ms': 1000}] * 3 + [{'status': 'timeout', 'latency_ms': '', 'capped_latency_ms': T}] * 2
    a, b = D.capped_metrics(A, T), D.capped_metrics(B, T)
    assert (a['QCR_pct'], a['TR_pct'], a['CML_ms'], a['mean_completed_only_ms']) == (100, 0, 3000, 3000)
    assert (b['QCR_pct'], b['TR_pct'], b['mean_completed_only_ms']) == (60, 40, 1000) and abs(b['CML_ms'] - 12600) < 1e-9
    assert b['p95_censored'] is True and a['p95_censored'] is False


# --------------------------------------------------------------------------------------------- D5: identical mutations
class RecClient:
    def __init__(self):
        self.calls = []

    def execute_write(self, plan, ev):
        from methodology.tpcx_iot.stage6.materializer import physical_row
        row = physical_row(plan, ev)
        self.calls.append((plan['write_cql'], tuple(repr(row[c]) for c in plan['column_order'])))


def ledger_content(p):
    db = sqlite3.connect(p); r = (list(db.execute('SELECT event_id,payload FROM events ORDER BY rowid')), sorted(db.execute('SELECT * FROM applied'))); db.close()
    return r


@pytest.mark.parametrize('label', ['h_3f1449e05468', 'h_bdd6bbdce69f', 'b_tpcx_logical_raw', 'h_6745757bf865', 'h_aba788b8e7b7', 'h_977291c72920', 'h_6276d5b68197', 'h_b4bea9150d2e', 'h_a9983e2318a9'])
def test_d5_batched_outbox_sends_identical_mutations(tmp_path, label):
    comp, _, writes = plans(); h = comp[label]
    seed = events(stations=3, sensors=3, steps=20)
    a, b = RecClient(), RecClient()
    oa, ob = DurableOutbox(tmp_path / 'orig.sqlite'), D.BatchedOutbox(tmp_path / 'batched.sqlite')
    persist_all(a, h, seed, writes, oa); D.persist_all_batched(b, h, seed, writes, ob, batch=7)
    for i in range(5):                                                   # dynamic steps
        evs = events(stations=3, sensors=3, steps=1, first_step=20 + i)
        persist_step(a, h, evs, writes, oa); D.persist_step_batched(b, h, evs, writes, ob)
    assert a.calls == b.calls and len(a.calls) == (20 + 5) * 9 * len(h['tables'])
    assert oa.unapplied_count(h['tables']) == ob.unapplied_count(h['tables']) == 0
    oa.close(); ob.close()
    assert ledger_content(tmp_path / 'orig.sqlite') == ledger_content(tmp_path / 'batched.sqlite')


# --------------------------------------------------------------------------------------------- schedule / order identical to frozen
def test_s0_schedule_identical_to_frozen_step07():
    trace = []
    jobs = schedule_by_step(seed_steps=130, bench_steps=500, reads=120)
    for i in range(500):
        for j in jobs.get(i, []):
            p = make_probe(130 + i, j, sensors=3)
            trace.append([j, 130 + i, p['sensor_name'], p['recent'].start_ms, p['historical'].start_ms])
    import hashlib
    h = hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest()
    m = json.loads((CAPSULE / 'results_step07/benchmark/tpcx/S0/run1/manifest.json').read_text())
    assert {r['schedule_sha256'] for r in m['runs']} == {h}


def test_counterbalanced_order_rule_matches_frozen_for_12_variants():
    import importlib
    run = importlib.import_module('run_tpcx_dl')
    m = json.loads((CAPSULE / 'results_step07/benchmark/tpcx/S0/run1/manifest.json').read_text())
    labels = [v['label'] for v in json.loads((ES.V2 / 'PREREGISTRATION_TPCX_V1.json').read_text())['variants']]
    for rep, order in m['orders'].items():
        assert run.order_for(int(rep), labels) == order


def test_s0_oracle_answers_identical_to_frozen_records():
    """Answers of S0: result_rows of every Step 7 S0 record equals the frozen oracle's row count of the same probe."""
    import csv, gzip
    rows = list(csv.DictReader(gzip.open(CAPSULE / 'results_step07/analysis/RAW_RECORDS_tpcx_S0.csv.gz', 'rt')))
    jobs = schedule_by_step(seed_steps=130, bench_steps=500, reads=120)
    step_of = {j: 130 + i for i, js in jobs.items() for j in js}
    exp = {j: len(expected_rows_from_watermark(make_probe(step_of[j], j, sensors=3), stations=2)) for j in step_of}
    assert len(rows) == 7200 and all(int(r['returned_rows']) == exp[int(r['instance_id'])] for r in rows)
