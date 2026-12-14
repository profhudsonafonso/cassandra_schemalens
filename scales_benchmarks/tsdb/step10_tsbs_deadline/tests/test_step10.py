"""Step 10 (TSBS-DL-1.0) tests: logical deadline, draining, metrics, batch oracle, request equivalence with the frozen executor.

A fake driver with a VIRTUAL clock makes the timing deterministic (no sleeps): every request advances the clock by its
duration, or by the timeout it received when it is longer (driver OperationTimedOut).
"""
from __future__ import annotations

import gzip
import json
import sys
from collections import namedtuple
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(S10 / 'code'))
import deadline10 as D  # noqa: E402
import metrics10 as M  # noqa: E402
import oracle10 as O  # noqa: E402

REPO = S10.parents[2]
TSV = REPO / 'tsbs/v2_protocolo_v1'
Row = namedtuple('Row', 'timestamp_ns value')


class OperationTimedOut(Exception):
    pass


class ReadTimeout(Exception):
    pass


class NoHostAvailable(Exception):
    pass


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class RS:
    def __init__(self, rows, ps):
        self.current_rows = rows; self.paging_state = ps


class Fut:
    def __init__(self, sess, dur, outcome, timeout):
        self.s, self.dur, self.outcome, self.timeout = sess, dur, outcome, timeout

    def result(self):
        if self.dur > self.timeout:
            self.s.clock.t = round(self.s.clock.t + self.timeout, 9); raise OperationTimedOut('client timeout')
        self.s.clock.t = round(self.s.clock.t + self.dur, 9)   # virtual clock in exact nanoseconds
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class Prepared:
    def __init__(self, cql):
        self.cql = cql; self.fetch_size = None

    def bind(self, vals):
        return (self.cql, vals)


class FakeSession:
    """pages[(cql)] -> list of row lists; duration(call_index) -> seconds; errors{call_index: exc}."""

    def __init__(self, clock, pages=None, duration=lambda i: 0.01, errors=None):
        self.clock = clock; self.pages = pages or {}; self.duration = duration; self.errors = errors or {}
        self.calls = []; self.inflight_polls = []

    def prepare(self, cql):
        return Prepared(cql)

    def execute_async(self, bound, timeout=None, paging_state=None):
        i = len(self.calls); cql, vals = bound
        self.calls.append({'t': self.clock.t, 'timeout': timeout, 'cql': cql, 'vals': vals, 'page': paging_state or 0})
        if i in self.errors:
            return Fut(self, self.duration(i), self.errors[i], timeout)
        pg = self.pages.get(cql, [[]]); k = paging_state or 0
        nxt = k + 1 if k + 1 < len(pg) else None
        return Fut(self, self.duration(i), RS(pg[k], nxt), timeout)

    def get_pool_state(self):
        n = self.inflight_polls.pop(0) if self.inflight_polls else 0
        return {'h1': {'in_flights': [n]}}


def plan_runner(n_requests, cql='SELECT x FROM t WHERE k=?'):
    """bind_read_requests / execute_mock_rows stand-ins: n requests, result = concatenated rows."""
    bind = lambda plan, **p: [{'cql': cql, 'parameters': [j]} for j in range(n_requests)]
    mock = lambda plan, pairs: [r for _, rows in pairs for r in rows]
    return bind, mock


def run(sess, clock, n, T, mock=None):
    bind, m = plan_runner(n)
    dep = {'v3_routes': {'K': 'P'}}
    return D.timed_query(D.DLSession(sess, 'ks'), dep, {'instance_key': 'K', 'query_id': 'Q01', 'params': {}}, {'P': {}}, {}, 600,
                         False, T, bind, mock or m, clock=clock)


# ------------------------------------------------------------------ deadline
def test_d01_paging_identical_rows_and_order():
    c = Clock(); cql = 'SELECT x FROM t WHERE k=?'
    pages = {cql: [[Row(1, 1.0), Row(2, 2.0)], [Row(3, 3.0)], [Row(4, 4.0)]]}
    s = FakeSession(c, pages)
    r = run(s, c, 1, 30)
    assert r['status'] == 'completed' and r['pages'] == 3 and [x['timestamp_ns'] for x in r['result']] == [1, 2, 3, 4]
    assert [k['page'] for k in s.calls] == [0, 1, 2]


def test_d02_deadline_inside_paging_no_request_after_deadline():
    c = Clock(); cql = 'SELECT x FROM t WHERE k=?'
    s = FakeSession(c, {cql: [[Row(i, 0.0)] for i in range(10)]}, duration=lambda i: 4.0)
    r = run(s, c, 1, 10)
    assert r['status'] == 'timeout' and r['censored'] and r['capped_s'] == 10 and r['result'] is None
    assert all(k['t'] < 10 for k in s.calls)                      # nothing submitted at/after the deadline
    assert [round(k['timeout'], 6) for k in s.calls] == [10, 6, 2]  # driver wait limited to the remaining budget


def test_d03_driver_retry_inside_request_bounded_by_remaining():
    # a request whose internal driver retries would take 25 s with only 8 s left -> censored at the deadline, not error
    c = Clock(); s = FakeSession(c, duration=lambda i: 2.0 if i == 0 else 25.0)
    r = run(s, c, 3, 10)
    assert r['status'] == 'timeout' and abs(r['elapsed_s'] - 10) < 1e-9 and len(s.calls) == 2


def test_d04_errors_before_deadline_are_not_censored():
    c = Clock(); s = FakeSession(c, errors={1: ReadTimeout('server read timeout')}, duration=lambda i: 1.0)
    r = run(s, c, 3, 30)
    assert r['status'] == 'error' and not r['censored'] and r['capped_s'] == pytest.approx(2.0)
    c2 = Clock(); s2 = FakeSession(c2, errors={0: NoHostAvailable('down')})
    assert run(s2, c2, 2, 30)['status'] == 'infra_failure'


def test_d05_cancellation_and_drain_off_the_clock():
    c = Clock(); s = FakeSession(c, duration=lambda i: 50.0)
    r = run(s, c, 1, 30)
    assert r['status'] == 'timeout' and r['capped_s'] == 30
    s.inflight_polls = [2, 1, 1, 0]; idle = iter([False, False, True])
    st = D.drain(s, nodes_readstage=lambda: next(idle), clock=c, sleep=lambda x: setattr(c, 't', c.t + x))
    assert st['client_inflight_zero'] and st['server_readstage_idle'] and st['seconds'] > 0
    assert r['capped_s'] == 30                                      # drain time never enters the logical latency


def test_d06_cpu_bound_processing_after_deadline_is_timeout():
    c = Clock(); s = FakeSession(c, duration=lambda i: 1.0)

    def slow_mock(plan, pairs):
        c.t += 12.0; return ['x']
    r = run(s, c, 2, 10, mock=slow_mock)
    assert r['status'] == 'timeout' and r['result'] is None and r['overrun_s'] == pytest.approx(4.0) and r['capped_s'] == 10


def test_d07_thousand_calls_of_100ms():
    c = Clock(); s = FakeSession(c, duration=lambda i: 0.1)
    r = run(s, c, 1000, 10)
    assert r['status'] == 'timeout' and r['capped_s'] == 10
    assert len(s.calls) == 100 and max(k['t'] for k in s.calls) < 10   # 100 x 100 ms = 10 s; call 101 never submitted
    c2 = Clock(); s2 = FakeSession(c2, duration=lambda i: 0.1)
    r2 = run(s2, c2, 1000, 120)
    assert r2['status'] == 'completed' and r2['elapsed_s'] == pytest.approx(100.0)   # no individual call is slow


def test_d08_baseline_walk_identical_to_frozen():
    sys.path.insert(0, str(TSV / 'frozen_design')); sys.path.insert(0, str(TSV / 'tsbs_v1'))
    import measure as FM
    req = {'hostname': 'host_1', 'metric_name': 'usage_user', 'cql': 'X', 'parameters': ['host_1', 'usage_user', 10 ** 18, 10 ** 18 + 2 * 86_400 * 10 ** 9]}
    sid = {('host_1', 'usage_user', d): f's{d}' for d in ('2001-09-09', '2001-09-10', '2001-09-11')}
    frozen = []

    class FS:
        def exec(self, cql, params):
            frozen.append((cql, list(params))); return []
    FM.baseline_fetch(FS(), req, sid, 0, 10 ** 19)
    c = Clock(); s = FakeSession(c); D.baseline_fetch_dl(D.DLSession(s, 'ks'), req, sid, 0, 10 ** 19, D.Budget(30, c))
    assert [(k['cql'], list(k['vals'])) for k in s.calls] == frozen and len(frozen) >= 2


def test_d09_requests_identical_to_frozen_run_query():
    sys.path.insert(0, str(TSV / 'frozen_design'))
    from methodology.tsbs.stage5.runtime import bind_read_requests, execute_mock_rows
    sys.path.insert(0, str(TSV / 'tsbs_v1'))
    import freeze
    _d, plans, _w = freeze.design_objects()
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    inst = json.loads((TSV / 'data/query_instances.json').read_text())
    var = next(v for v in v3['variants'] if v['label'] == 'H_b232019d3428')
    dep = {'v3_routes': var['v3_routes']}
    for i in inst[::7]:
        plan = plans[dep['v3_routes'][i['instance_key']]]
        frozen = [(r['cql'], list(r['parameters'])) for r in bind_read_requests(plan, **i['params'])]
        c = Clock(); s = FakeSession(c)
        r = D.timed_query(D.DLSession(s, 'ks'), dep, i, plans, {}, 600, False, 30, bind_read_requests, execute_mock_rows, clock=c)
        assert r['status'] == 'completed', r['error']
        got = [(k['cql'], [x.isoformat() if hasattr(x, 'isoformat') else x for x in k['vals']]) for k in s.calls]
        assert got == [(q, [x for x in p]) for q, p in frozen]


# ------------------------------------------------------------------ metrics
def _rows(variant, lat, T):
    out = []
    for i, x in enumerate(lat):
        st = 'timeout' if x is None else 'completed_correct'
        out.append({'variant': variant, 'template': 'Q01', 'rep': 1, 'status': st, 'capped_s': T if x is None else x})
    return out


def test_m01_spec_example_qcr_tr_cml():
    a = M.cell(_rows('A', [1, 2, 3, 4, 5], 30), 30); b = M.cell(_rows('B', [1, 1, 1, None, None], 30), 30)
    assert (a['QCR'], a['TR'], a['CML_s'], a['mean_completed_correct_s']) == (100, 0, 3, 3)
    assert (b['QCR'], b['TR'], round(b['CML_s'], 6), b['mean_completed_correct_s']) == (60, 40, 12.6, 1)
    assert b['p99_censored'] and not a['p99_censored']


def test_m02_errors_carry_no_latency_and_r4_order():
    rows = _rows('A', [1, 2], 30) + [{'variant': 'A', 'template': 'Q01', 'rep': 1, 'status': 'error', 'capped_s': None}]
    c = M.cell(rows, 30)
    assert c['ER'] == pytest.approx(100 / 3) and c['CML_s'] == 1.5
    order = M.r4_order({'X': {'QCR_u': 90.0, 'CML_u_s': 1.0}, 'Y': {'QCR_u': 100.0, 'CML_u_s': 9.0}, 'Z': {'QCR_u': 100.0, 'CML_u_s': 2.0}})
    assert order == ['Z', 'Y', 'X']
    assert M.kendall_tau(['a', 'b', 'c'], ['a', 'b', 'c']) == 1.0 and M.kendall_tau(['a', 'b', 'c'], ['c', 'b', 'a']) == -1.0


# ------------------------------------------------------------------ batch oracle
def test_o01_batch_oracle_equals_frozen_on_fixture(tmp_path):
    sys.path.insert(0, str(TSV / 'frozen_design')); sys.path.insert(0, str(TSV / 'tsbs_v1'))
    from methodology.tsbs.stage9.dataset import load_cpu_dataset, write_small_fixture
    from oracle import Oracle
    f = tmp_path / 'fx.txt'; write_small_fixture(f, hosts=12, hours=30, interval_seconds=600)
    ds = load_cpu_dataset(f, max_observations=100000)
    hosts = ds['hostnames']; s0 = ds['start_ns']
    insts = [{'instance_key': f'{q}_{j}', 'query_id': q, 'params': {'hostnames': hosts if j else hosts[:3], 'start_ns': s0 + 1234567890 + j,
                                                                      'end_ns': s0 + (7 + j) * 3_600_000_000_000 + 17}}
             for q in O.SPEC for j in (0, 1)]
    ref = Oracle(ds['events']); new, meta = O.precompute(f, insts)
    for i in insts:
        assert json.dumps(ref.answer(i['query_id'], i['params']), sort_keys=True) == json.dumps(new[i['instance_key']], sort_keys=True)
    assert meta['series_ids'] == ds['series_ids'] and meta['start_ns'] == ds['start_ns'] and meta['last_ns'] == ds['last_ns']


def test_o02_equivalence_manifests_if_present():
    for s in ('S0', 'S1', 'S2'):
        p = S10 / f'manifests/ORACLE_EQUIVALENCE_{s}.json'
        if p.exists():
            d = json.loads(p.read_text())
            assert d['equivalent'] and d['tolerant_equal'] == d['instances'] and not d['mismatches']
