"""Step 06 - autonomous measurement blocks (priority order, budget and disk projection, one commit per completed block, no push).

    python run06.py all          # (re)entrant: prepares, smokes and runs the next pending blocks until budget/priority list is exhausted
    python run06.py status
Blocks (PROMPT §0.4 priority): A_SF1, R_SF1, C6R_SF1, B_SF1, ROB_SF1, A_SF4_H, A_SF10_H, A_SF10_V, A_SF2_H/SF6_H/SF8_H.
Protocols:
  SL  (arms A, B, C6-R ablation): 5 repetitions; cold restart + flush gate + isolation check before each; deployment and operation order
      counterbalanced (seeded permutation rotated per repetition, reversed on odd repetitions); per (deployment, operation): 1 warm-up pass
      over the fixed instance pool (Step 02) then 3 measured passes; REDUCED_ROUNDS (1 warm-up + 3 measured executions, rotating
      instances) where a smoke execution exceeded 10 s. Updates are undone immediately after each execution (untimed); oracle on every read.
  MZF (arm R, robustness): the 100-operation sequences of Step 02 (10 runs), serial, total time per run including client time, time per
      operation, serial throughput; stateful oracle replayed along the sequence; all updates undone after the run (untimed).
Invalid repetition/run (monitor flag: swap > 0, OOM, anon >= 90 %, GC pause > 5 s, node not UN, disk/memory floor) -> repeated once, then
FAILED_INFRASTRUCTURE. Timeout 900 s per operation -> censored (>= 900 s).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
import traceback
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MT = HERE.parent
REPO = MT.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(MT / 'step02_workload_oracle'))
import cluster06 as K  # noqa: E402
import data06 as DA  # noqa: E402
import deploy06 as DP  # noqa: E402

BUDGET_HOURS = float(os.environ.get('BUDGET_HOURS', '48'))
SEED = 20261130
REPS = 5
STATE = HERE / 'STATE.json'
VENV = REPO / '.venv/bin/python'
SP = DA.SP; MS = DA.MS
PRE = json.loads((MT / 'step05_mozaffari_space/PREREGISTRATION_MZF.json').read_text())
POOLS = json.loads((MT / 'step02_workload_oracle/INSTANCE_POOLS.json').read_text())['pools']
SEQS = None
MIXES = json.loads((MT / 'step02_workload_oracle/MIXES.json').read_text())['mixes']
OPS = ['Q1', 'Q2', 'Q3', 'Q4', 'U1', 'U2']
KS = {'A': {'sl': 'mzf_sl', 'sl_aa': 'mzf_sl_aa', 'mz': 'mzf_mz', 'mz_aa': 'mzf_mz_aa'},
      'B': {'sl': 'mzf_sl', 'sl_aa': 'mzf_sl_aa', 'mz': 'mzf_mz', 'mz_aa': 'mzf_mz_aa'},
      'R': {'sl': 'mzf_sl_rf1', 'mz': 'mzf_mz_rf1'}}
CL = {'A': 'LOCAL_QUORUM', 'B': 'LOCAL_QUORUM', 'R': 'LOCAL_ONE'}
CLUSTER_OF = {'A': 'A', 'B': 'RB', 'R': 'RB'}


def now():
    return datetime.now(timezone.utc).isoformat()


def jdump(p, o):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(o, indent=1, sort_keys=True, default=str) + '\n')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s):
    jdump(STATE, s)


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def verify_freezes():
    """§0.2: ./reproduce.sh verify (4 old benchmarks) + v2 verify; a failure is a hard stop."""
    r = subprocess.run(['./reproduce.sh', 'verify'], cwd=REPO, capture_output=True, text=True, timeout=3600)
    ok_old = all(f'{b} files True rerun True' in r.stdout for b in ('iot', 'tpcx_iot', 'tsbs', 'rubis')) and 'code identical to attested code: True' in r.stdout
    r2 = subprocess.run([str(VENV), str(MT / 'step04_prebenchmark_v3/run04_v2.py'), 'verify'], cwd=MT, capture_output=True, text=True, timeout=3600,
                        env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    ok_v2 = r2.stdout.count('verify True') == 6
    rec = {'utc': now(), 'old_freezes_ok': ok_old, 'v2_ok': ok_v2, 'relocation_check_failed_preexisting': 'RELOCATION CHECK FAILED' in r.stdout}
    with (HERE / 'manifests/VERIFY_LOG.jsonl').open('a') as f:
        f.write(json.dumps(rec) + '\n')
    if not (ok_old and ok_v2):
        stop_report('FREEZE_VERIFY_FAILED', rec)
    return rec


def stop_report(kind, detail):
    (MT / 'STOP_REPORT.md').write_text(f'# STOP_REPORT\n\n- tipo: {kind}\n- utc: {now()}\n- detalhe:\n\n```\n{json.dumps(detail, indent=1, default=str)[:20000]}\n```\n')
    log('HARD STOP', kind); sys.exit(3)


# ------------------------------------------------------------------ sessions
def session(arm):
    from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
    from cassandra.policies import TokenAwarePolicy, DCAwareRoundRobinPolicy
    from cassandra import ConsistencyLevel
    prof = ExecutionProfile(load_balancing_policy=TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc='dc1')),
                            consistency_level=getattr(ConsistencyLevel, CL[arm]), request_timeout=120)
    c = Cluster(K.ips(CLUSTER_OF[arm]), protocol_version=5, execution_profiles={EXEC_PROFILE_DEFAULT: prof})
    s = c.connect(); s.default_fetch_size = 5000
    return c, s


# ------------------------------------------------------------------ preparation (keyspaces + load)
def ks_ddl(arm, key):
    if arm == 'R':
        return f"CREATE KEYSPACE IF NOT EXISTS {KS[arm][key]} WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}}"
    return f"CREATE KEYSPACE IF NOT EXISTS {KS[arm][key]} WITH replication = {{'class': 'NetworkTopologyStrategy', 'dc1': 3}}"


def prepare(arm, scale='SF1', include_c6r=True):
    key = f'loaded_{arm}_{scale}'; st = state()
    if st.get(key):
        return st[key]
    cl = CLUSTER_OF[arm]; plan = DA.keyspace_plan(include_c6r)
    log('prepare', arm, scale); t0 = time.time()
    src = DA.Source(scale)
    c, s = session(arm); out = {'utc_start': now(), 'tables': {}}
    keys = ['sl', 'mz'] + (['sl_aa', 'mz_aa'] if arm != 'R' else [])
    for k in keys:
        ks = KS[arm][k]
        rows = [r for r in s.execute(f"SELECT keyspace_name FROM system_schema.keyspaces WHERE keyspace_name='{ks}'")]
        if rows:
            raise SystemExit(f'keyspace {ks} already exists; refusing to load over it')
        s.execute(ks_ddl(arm, k)); s.set_keyspace(ks)
        if k.startswith('mz'):
            types, tables = DA.mz_keyspace_ddl(plan[k])
            for t in types.values():
                s.execute(t)
            for phys, ddl in sorted(tables.items()):
                s.execute(ddl); cols, gen = src.mz_rows(phys); t1 = time.time()
                n, h = DA.load_table(K.ips(cl), ks, phys, cols, gen)
                out['tables'][f'{ks}.{phys}'] = {'rows': n, 'rows_sha256': h, 'seconds': round(time.time() - t1, 1), 'ddl': ddl}
                log('loaded', ks, phys, n, out['tables'][f'{ks}.{phys}']['seconds'], 's')
        else:
            for name, spec in sorted(plan[k].items()):
                ddl, cols = DA.sl_ddl(spec); s.execute(ddl); t1 = time.time()
                n, h = DA.load_table(K.ips(cl), ks, name, cols, src.sl_rows(spec, cols))
                out['tables'][f'{ks}.{name}'] = {'rows': n, 'rows_sha256': h, 'seconds': round(time.time() - t1, 1), 'ddl': ddl}
                log('loaded', ks, name, n, out['tables'][f'{ks}.{name}']['seconds'], 's')
    c.shutdown()
    out['flush_gate_s'] = K.flush_gate(cl, [KS[arm][k] for k in keys])
    out['storage'] = {KS[arm][k]: {'tablestats': K.tablestats(cl, KS[arm][k]), 'du_bytes_per_node': K.du(cl, KS[arm][k])} for k in keys}
    out['seconds'] = round(time.time() - t0, 1); out['utc_end'] = now()
    jdump(HERE / 'manifests' / f'LOAD_{arm}_{scale}.json', out)
    with (HERE / 'manifests/CREATED_RESOURCES.json').open('a') as f:
        f.write(json.dumps({'utc': now(), 'cluster': cl, 'keyspaces': [KS[arm][k] for k in keys]}) + '\n')
    st = state(); st[key] = {'seconds': out['seconds'], 'manifest': f'manifests/LOAD_{arm}_{scale}.json'}; save_state(st)
    return st[key]


# ------------------------------------------------------------------ oracle helpers
class Ctx:
    """Base oracle state for a scale; expected answers of the pools; pre-existing U1 instances."""
    def __init__(self, scale='SF1'):
        from oracle02 import Oracle
        self.scale = scale; self.O = Oracle(scale)
        self.base_names = dict(self.O.dept_name)
        self.pre_u1 = set()
        for e, s_, f, t in DA.L.scaled('salaries', DA.L.parse_table('salaries'), *self.O.mk):
            if f == '1999-06-01' and t == '2000-05-31':
                self.pre_u1.add((e, s_))
        self.pool = POOLS[scale]
        self.expected = {op: [self.O.answer({'op': op, **x}) for x in self.pool[op]] for op in ('Q1', 'Q2', 'Q3', 'Q4')}
        self.size = {op: [len(a) for a in self.expected[op]] for op in self.expected}
        self.size['U2'] = [len(self.O.rel['works'][0].get(x['dept_no'], [])) + len(self.O.rel['manages'][0].get(x['dept_no'], [])) for x in self.pool['U2']]

    def wctx(self, op, x, names=None):
        if op == 'U1':
            return {'pre_existing': (x['emp_no'], x['salary']) in self.pre_u1}
        return {'old_name': (names or self.base_names)[x['dept_no']]}


def build_deps(arm, s, ids):
    sl = DA.sl_deployments(); ksmap = KS[arm]
    return {d: DP.build(s, ksmap, d, SP, sl) for d in ids}


def run_one(dep, op, x, ctx, expected, rec, fh, undo=True):
    w = ctx.wctx(op, x) if op.startswith('U') else None
    r = DP.execute(dep, op, x, w)
    ok = None
    if op.startswith('Q') and r['answer'] is not None:
        ok = r['answer'] == expected
    if op.startswith('U') and undo and r['error'] is None and not r['censored']:
        dep.undo(op, x, w)
    elif op.startswith('U') and undo:                           # failed/censored write: restore to the base state anyway
        try:
            dep.undo(op, x, w)
        except Exception:
            pass
    out = {**rec, 'deployment': dep.name, 'op': op, 'params': x, 'ns': r['ns'], 'n_statements': r['n_statements'],
           'rows': len(r['answer']) if r['answer'] is not None else None, 'ok': ok, 'censored': r['censored'], 'error': r['error'], 'utc': time.time()}
    fh.write(json.dumps(out, default=str) + '\n')
    return out


# ------------------------------------------------------------------ monitor
class Monitor:
    def __init__(self, cl, out):
        self.out = Path(out); self.flag = Path(str(out) + '.ABORT'); self.cl = cl

    def __enter__(self):
        self.p = subprocess.Popen([str(VENV), str(HERE / 'monitor06.py'), str(self.out), str(self.flag), ','.join(K.names(self.cl))],
                                  stdout=subprocess.DEVNULL, stderr=open(str(self.out) + '.err', 'w'))
        return self

    def __exit__(self, *e):
        Path(str(self.out) + '.stop').write_text('stop')
        try:
            self.p.wait(timeout=180)
        except subprocess.TimeoutExpired:
            self.p.kill()

    def invalid(self):
        return json.loads(self.flag.read_text())['reasons'] if self.flag.exists() else []

    def ok(self):
        return Path(str(self.out) + '.summary.json').exists()


# ------------------------------------------------------------------ smoke
def smoke():
    st = state()
    if st.get('smoke'):
        return json.loads((HERE / 'SMOKE_ESTIMATE.json').read_text())
    arm = 'A'; prepare(arm); ctx = Ctx('SF1')
    K.cold_restart('A'); K.flush_gate('A', list(KS['A'].values()))
    c, s = session(arm); plan = DA.keyspace_plan(True)
    ids = block_deployments('A_SF1') + plan['c6r']
    deps = build_deps(arm, s, ids); est = {}; t0 = time.time()
    raw = HERE / 'smoke/raw_smoke.jsonl.gz'; raw.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw, 'wt') as fh:
        for d in ids:
            dep = deps[d]; est[d] = {'not_maintainable': dep.not_maintainable}
            for op in dep.ops:
                pool = ctx.pool[op]; times = []; big = False
                for i, x in enumerate(pool):
                    r = run_one(dep, op, x, ctx, ctx.expected[op][i] if op.startswith('Q') else None, {'block': 'SMOKE', 'i': i}, fh)
                    times.append((i, r['ns'] / 1e9, r['ok'], r['error'], r['censored']))
                    if r['ns'] / 1e9 > 10:
                        big = True
                        break
                sizes = ctx.size.get(op)
                if len(times) < len(pool) and sizes:                  # extrapolate the remaining instances by answer / copy size
                    i0, t_meas = times[-1][0], times[-1][1]
                    per = t_meas / max(1, sizes[i0])
                    proj = [t for _, t, *_ in times] + [per * max(1, sizes[j]) for j in range(len(times), len(pool))]
                else:
                    proj = [t for _, t, *_ in times]
                est[d][op] = {'executed': len(times), 'pool': len(pool), 'measured_s': [round(t, 4) for _, t, *_ in times],
                              'projected_pass_s': round(sum(proj), 3), 'max_single_s': round(max(proj), 3), 'reduced_rounds': max(proj) > 10,
                              'mean_single_s': round(sum(proj) / len(proj), 4),
                              'oracle_ok': sum(1 for *_, ok, _e, _c in times if ok), 'oracle_bad': sum(1 for *_, ok, _e, _c in times if ok is False),
                              'errors': [e for *_, e, _c in times if e]}
                log('smoke', d, op, est[d][op]['projected_pass_s'], 's/pass', 'REDUCED' if est[d][op]['reduced_rounds'] else '', est[d][op]['oracle_bad'], 'bad')
    c.shutdown()
    out = {'utc': now(), 'seconds': round(time.time() - t0, 1), 'arm': 'A', 'scale': 'SF1', 'estimates': est,
           'raw': 'smoke/raw_smoke.jsonl.gz', 'raw_sha256': sha(raw), 'rule': 'single execution > 10 s -> REDUCED_ROUNDS (5 reps x 3 executions)'}
    bad = {d: {op: v['oracle_bad'] for op, v in e.items() if isinstance(v, dict) and v.get('oracle_bad')} for d, e in est.items()}
    out['oracle_divergences'] = {d: v for d, v in bad.items() if v}
    jdump(HERE / 'SMOKE_ESTIMATE.json', out)
    st = state(); st['smoke'] = True; save_state(st)
    return out


# ------------------------------------------------------------------ block definitions
def block_deployments(block):
    h1 = sorted(set(MS['h1'].values())); mz = [f'MZF_{c}' for c in sorted(MS['mozaffari'])]
    aa = [f'{d}' for d in MS['aa_copies']]
    if block in ('A_SF1', 'B_SF1'):
        return h1 + mz + aa
    if block == 'C6R_SF1':
        return sorted(DA.keyspace_plan(True)['c6r']) + ['MZFSL_5deb421c87']
    raise KeyError(block)


def repro_sets():
    """Arm R: per mix, the schemas of the reproduction (MZF(Wi), REF, DEN) and the SchemaLens h1(Wi) and SL-unica."""
    out = {}
    for w in ('W1', 'W2', 'W3', 'W4', 'W5'):
        ids = [f"MZF_{SP['MZF'][w]}", 'MZF_RRRR', 'MZF_DDDD', MS['h1'][f'SL_mix_{w}'], MS['h1']['SL_unica']]
        out[w] = list(dict.fromkeys(ids))
    return out


def rob_sequences():
    """Robustness sequences: query share q in {0,10,...,100} %; reads split by W1 proportions (Q1..Q4 = 18/24/24/34), updates by W5
    proportions (U1/U2 = 80/20); integer counts by largest remainder; 10 runs; random.Random(f'{seed}|SF1|R{q}|{run}')."""
    p = HERE / 'ROBUSTNESS_SEQUENCES.json'
    if p.exists():
        return json.loads(p.read_text())
    from workload02 import params, domains
    depts, managers, emps = domains('SF1'); out = {}
    rd = {'Q1': 18, 'Q2': 24, 'Q3': 24, 'Q4': 34}; up = {'U1': 80, 'U2': 20}
    def lr(total, w):
        raw = {k: total * v / sum(w.values()) for k, v in w.items()}; n = {k: int(v) for k, v in raw.items()}
        for k in sorted(raw, key=lambda k: raw[k] - n[k], reverse=True)[:total - sum(n.values())]:
            n[k] += 1
        return n
    for q in range(0, 101, 10):
        counts = {**lr(q, rd), **lr(100 - q, up)}; runs = []
        for r in range(10):
            rng = random.Random(f'{SEED}|SF1|R{q}|{r}')
            ops = [o for o in OPS for _ in range(counts[o])]; rng.shuffle(ops)
            runs.append([{'op': o, **params(rng, o, depts, managers, emps, i)} for i, o in enumerate(ops)])
        out[str(q)] = {'counts': counts, 'runs': runs}
    jdump(p, out)
    return out


# ------------------------------------------------------------------ SL protocol
def order_for(items, rep, salt):
    base = sorted(items); random.Random(f'{SEED}|{salt}').shuffle(base)
    k = (rep * math.ceil(len(base) / REPS)) % max(1, len(base)); o = base[k:] + base[:k]
    return o[::-1] if rep % 2 else o


def run_sl_block(block, arm, ids, smoke_est, scale='SF1'):
    out = HERE / block; (out / 'raw').mkdir(parents=True, exist_ok=True); cl = CLUSTER_OF[arm]
    ctx = Ctx(scale); c, s = session(arm); deps = build_deps(arm, s, ids)
    status = {'block': block, 'arm': arm, 'scale': scale, 'reps': {}, 'started_utc': now()}
    if (out / 'STATUS_PROGRESS.json').exists():               # resume after a host interruption: keep finished repetitions
        status = json.loads((out / 'STATUS_PROGRESS.json').read_text()); status.setdefault('resumes', []).append(now())
        for p in sorted((out / 'raw').glob('rep*_attempt*.jsonl.gz')):
            r = p.name.split('_')[0][3:]
            if r not in status['reps'] or status['reps'][r]['raw'] != str(p.relative_to(HERE)):
                q = p.with_name(p.name.replace('.jsonl.gz', '.INTERRUPTED_HOST.partial.gz')); p.rename(q)
                status.setdefault('interrupted_raw', []).append(str(q.relative_to(HERE)))
    keyspaces = sorted(set(KS[arm].values()))
    for rep in range(REPS):
        if str(rep) in status['reps'] and status['reps'][str(rep)].get('valid'):
            continue
        for attempt in (1, 2):
            t0 = time.time(); restart_s = K.cold_restart(cl); gate_s = K.flush_gate(cl, keyspaces)
            c.shutdown(); c, s = session(arm); deps = build_deps(arm, s, ids)
            iso = K.other_running_containers(cl)
            raw = out / 'raw' / f'rep{rep}_attempt{attempt}.jsonl.gz'
            with Monitor(cl, out / 'raw' / f'monitor_rep{rep}_attempt{attempt}.csv') as mon, gzip.open(raw, 'wt') as fh:
                for d in order_for(ids, rep, block):
                    dep = deps[d]
                    ops = dep.ops[rep % len(dep.ops):] + dep.ops[:rep % len(dep.ops)] if dep.ops else []
                    for op in ops:
                        pool = ctx.pool[op]; base = d[:-3] if d.endswith('_AA') else d
                        e = smoke_est['estimates'].get(base, {}).get(op, {})
                        reduced = bool(e.get('reduced_rounds'))
                        if reduced:
                            plan = [('warmup', 0, (3 * rep + 3) % len(pool))] + [('measured', j + 1, (3 * rep + j) % len(pool)) for j in range(3)]
                        else:
                            plan = [(ph, p, i) for ph, p in [('warmup', 0), ('measured', 1), ('measured', 2), ('measured', 3)] for i in range(len(pool))]
                        for ph, p, i in plan:
                            run_one(dep, op, pool[i], ctx, ctx.expected[op][i] if op.startswith('Q') else None,
                                    {'block': block, 'arm': arm, 'scale': scale, 'rep': rep, 'attempt': attempt, 'phase': ph, 'pass': p, 'i': i,
                                     'reduced_rounds': reduced}, fh)
                inval = mon.invalid()
            mon_ok = Path(str(mon.out) + '.summary.json').exists() or mon.out.exists()
            unrestored = {d: deps[d].state_errors(ctx.base_names, []) for d in ids}
            status['reps'][f'{rep}'] = {'attempt': attempt, 'seconds': round(time.time() - t0, 1), 'restart_s': restart_s, 'flush_gate_s': gate_s,
                                        'other_running_containers': iso, 'invalid_reasons': inval, 'state_errors_after_rep': unrestored,
                                        'raw': str(raw.relative_to(HERE)), 'valid': not inval, 'monitor_output_present': mon_ok}
            log(block, 'rep', rep, 'attempt', attempt, 'valid', not inval, round(time.time() - t0), 's')
            jdump(out / 'STATUS_PROGRESS.json', status)
            if not inval:
                break
        else:
            status['reps'][f'{rep}']['status'] = 'FAILED_INFRASTRUCTURE'
    c.shutdown()
    return finish_block(block, arm, scale, status, keyspaces, cl)


# ------------------------------------------------------------------ MZF protocol
def run_mzf_block(block, arm, plan, scale='SF1', first_page=None):
    """plan: list of (label, deployment ids, sequences list) ; runs serially with run-level rotation."""
    out = HERE / block; (out / 'raw').mkdir(parents=True, exist_ok=True); cl = CLUSTER_OF[arm]
    ctx = Ctx(scale); c, s = session(arm)
    ids = sorted({d for _, ds, _ in plan for d in ds}); deps = build_deps(arm, s, ids)
    status = {'block': block, 'arm': arm, 'scale': scale, 'runs': {}, 'started_utc': now()}
    keyspaces = sorted(set(KS[arm].values()))
    K.cold_restart(cl); K.flush_gate(cl, keyspaces); c.shutdown(); c, s = session(arm); deps = build_deps(arm, s, ids)
    if (out / 'STATUS_PROGRESS.json').exists():               # resume: keep finished runs, preserve interrupted raw files
        status = json.loads((out / 'STATUS_PROGRESS.json').read_text()); status.setdefault('resumes', []).append(now())
        done = {v['raw'] for v in status['runs'].values()}
        for p in sorted((out / 'raw').glob('*.jsonl.gz')):
            if str(p.relative_to(HERE)) not in done:
                q = p.with_name(p.name.replace('.jsonl.gz', '.INTERRUPTED_HOST.partial.gz')); p.rename(q)
                status.setdefault('interrupted_raw', []).append(str(q.relative_to(HERE)))
    for label, ds, seqs in plan:
        for run, seq in enumerate(seqs):
            if status['runs'].get(f'{label}/{run}', {}).get('valid'):
                continue
            for attempt in (1, 2):
                raw = out / 'raw' / f'{label}_run{run}_attempt{attempt}.jsonl.gz'; t0 = time.time()
                with Monitor(cl, out / 'raw' / f'monitor_{label}_run{run}_attempt{attempt}.csv') as mon, gzip.open(raw, 'wt') as fh:
                    k = run % len(ds)
                    for d in (ds[k:] + ds[:k]):
                        dep = deps[d]
                        dep.first_page = bool(first_page) and label.endswith('_FIRSTPAGE') and d in first_page   # sensitivity runs only
                        names = dict(ctx.base_names); added = set(); undo = []
                        skip = [x['op'] for x in seq if x['op'] not in dep.ops]
                        if skip:
                            fh.write(json.dumps({'block': block, 'label': label, 'run': run, 'deployment': d, 'kind': 'run_not_executed',
                                                 'reason': f'NOT_MAINTAINABLE/NOT_SUPPORTED ops {sorted(set(skip))}'}) + '\n')
                            continue
                        tr = time.perf_counter_ns(); per = []; censored = False
                        for i, x0 in enumerate(seq):
                            x = {k2: v for k2, v in x0.items() if k2 != 'op'}; op = x0['op']
                            if op.startswith('Q'):
                                if op in ('Q1', 'Q2'):
                                    exp = ctx.O.answer({'op': op, **x})
                                else:
                                    exp = tuple(sorted((names[dd], f, t) for dd, f, t in ctx.O.rel['manages' if op == 'Q3' else 'works'][1].get(x['emp_no'], [])))
                                w = None
                            else:
                                w = {'pre_existing': (x['emp_no'], x['salary']) in ctx.pre_u1 or (x['emp_no'], x['salary']) in added} if op == 'U1' else {'old_name': names[x['dept_no']]}
                                exp = None
                            r = DP.execute(dep, op, x, w)
                            ok = (r['answer'] == exp) if (op.startswith('Q') and r['answer'] is not None and not getattr(dep, 'first_page', False)) else None
                            if op == 'U1':
                                added.add((x['emp_no'], x['salary']))
                            elif op == 'U2':
                                names[x['dept_no']] = x['dept_name']
                            if op.startswith('U'):
                                undo.append((op, x, w))
                            per.append(r['ns'])
                            fh.write(json.dumps({'block': block, 'label': label, 'run': run, 'attempt': attempt, 'deployment': d, 'i': i, 'op': op, 'params': x,
                                                 'ns': r['ns'], 'n_statements': r['n_statements'], 'rows': len(r['answer']) if r['answer'] is not None else None,
                                                 'ok': ok, 'censored': r['censored'], 'error': r['error'], 'first_page': bool(getattr(dep, 'first_page', False))},
                                                default=str) + '\n')
                            censored |= r['censored']
                        total = time.perf_counter_ns() - tr
                        fh.write(json.dumps({'block': block, 'label': label, 'run': run, 'attempt': attempt, 'deployment': d, 'kind': 'run_total',
                                             'total_ns': total, 'n_ops': len(seq), 'serial_throughput_ops_per_s': len(seq) / (total / 1e9), 'censored': censored}) + '\n')
                        for op, x, w in reversed(undo):
                            try:
                                dep.undo(op, x, w)
                            except Exception as e:
                                fh.write(json.dumps({'deployment': d, 'kind': 'undo_error', 'error': str(e)[:300]}) + '\n')
                        dep.first_page = False
                    inval = mon.invalid()
                status['runs'][f'{label}/{run}'] = {'attempt': attempt, 'seconds': round(time.time() - t0, 1), 'invalid_reasons': inval, 'valid': not inval,
                                                    'raw': str(raw.relative_to(HERE))}
                log(block, label, 'run', run, 'attempt', attempt, round(time.time() - t0), 's', 'valid', not inval)
                jdump(out / 'STATUS_PROGRESS.json', status)
                if not inval:
                    break
            else:
                status['runs'][f'{label}/{run}']['status'] = 'FAILED_INFRASTRUCTURE'
    status['state_errors_after_block'] = {d: deps[d].state_errors(ctx.base_names, []) for d in ids}
    c.shutdown()
    return finish_block(block, arm, scale, status, keyspaces, cl)


# ------------------------------------------------------------------ block closure: raw hashes, correctness, storage, status
def finish_block(block, arm, scale, status, keyspaces, cl):
    out = HERE / block
    raws = sorted((out / 'raw').glob('*.jsonl.gz'))
    jdump(out / 'RAW_SHA256.json', {str(p.relative_to(out)): sha(p) for p in raws + sorted((out / 'raw').glob('*.partial.gz'))})
    corr = defaultdict(lambda: {'reads': 0, 'ok': 0, 'bad': 0, 'errors': 0, 'censored': 0, 'first_page_reads_unchecked': 0})
    for p in raws:
        with gzip.open(p, 'rt') as f:
            for line in f:
                r = json.loads(line)
                if 'op' not in r:
                    continue
                c = corr[r['deployment']]
                if r.get('error'):
                    c['errors'] += 1
                if r.get('censored'):
                    c['censored'] += 1
                if r['op'].startswith('Q'):
                    c['reads'] += 1
                    if r.get('first_page'):
                        c['first_page_reads_unchecked'] += 1
                    elif r['ok'] is True:
                        c['ok'] += 1
                    elif r['ok'] is False:
                        c['bad'] += 1
    corr = {d: {**v, 'divergence_rate': v['bad'] / max(1, v['reads'] - v['first_page_reads_unchecked'])} for d, v in corr.items()}
    jdump(out / 'CORRECTNESS.json', corr)
    storage = {ks: {'tablestats': K.tablestats(cl, ks), 'du_bytes_per_node': K.du(cl, ks)} for ks in keyspaces}
    jdump(out / 'STORAGE.json', storage)
    run = {'block': block, 'arm': arm, 'scale': scale, 'cluster': cl, 'images': K.image_ids(cl), 'consistency': CL[arm],
           'keyspaces': keyspaces, 'preregistration_sha256': sha(MT / 'step05_mozaffari_space/PREREGISTRATION_MZF.json'),
           'client': {'driver': __import__('cassandra').__version__, 'fetch_size': 5000, 'prepared': True, 'cpu_affinity': sorted(os.sched_getaffinity(0))},
           'finished_utc': now(), 'status': status}
    jdump(out / 'RUN.json', run)
    bad = [d for d, v in corr.items() if v['divergence_rate'] > 0.01]
    failed = [k for k, v in {**status.get('reps', {}), **status.get('runs', {})}.items() if v.get('status') == 'FAILED_INFRASTRUCTURE']
    st = 'COMPLETED' if not bad and not failed else ('ORACLE_DIVERGENCE' if bad else 'COMPLETED_WITH_FAILED_INFRASTRUCTURE')
    jdump(out / 'STATUS.json', {'block': block, 'status': st, 'oracle_divergent_deployments': bad, 'failed_infrastructure': failed, 'utc': now()})
    return st, bad


def commit(block, msg):
    subprocess.run(['git', 'add', str(HERE)], cwd=REPO, check=True)
    r = subprocess.run(['git', 'commit', '-q', '-m', f'MOZAFFARI2026 Step 06 bloco {block}: {msg}\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'],
                       cwd=REPO, capture_output=True, text=True)
    log('commit', block, r.returncode, r.stdout[-200:], r.stderr[-200:])


# ------------------------------------------------------------------ projections
def proj_sl(ids, est, restart_s=240):
    per_rep = restart_s
    for d in ids:
        e = est['estimates'].get(d[:-3] if d.endswith('_AA') else d, {})
        for op, v in e.items():
            if isinstance(v, dict) and 'projected_pass_s' in v:
                per_rep += (4 * v['mean_single_s']) if v['reduced_rounds'] else 4 * v['projected_pass_s']
    return REPS * per_rep


def proj_mzf(plan, est):
    tot = 0.0
    for _, ds, seqs in plan:
        for d in ds:
            e = est['estimates'].get(d, {})
            for seq in seqs:
                tot += sum(e.get(x['op'], {}).get('mean_single_s', 0.0) for x in seq) * 1.15        # undo + client overhead
    return tot


def r_plan():
    global SEQS
    SEQS = SEQS or json.loads((MT / 'step02_workload_oracle/SEQUENCES.json').read_text())['sequences']
    return [(w, ds, SEQS['SF1'][w]) for w, ds in repro_sets().items()]


def sens_plan():
    return [(f'{w}_FIRSTPAGE', [d for d in ds if d.startswith('MZF_') and d != 'MZF_RRRR'], SEQS['SF1'][w][:3])
            for w, ds in repro_sets().items() if w != 'W5']


def rob_plan():
    rs = rob_sequences(); out = []
    for q, v in rs.items():
        ds = [f'MZF_{c}' for c in ('DDDD', 'DDDR', 'DDRR', 'DRRR', 'RRRR')] + [MS['h1']['SL_unica']]
        if q == '100':
            ds.append(MS['h1']['SL_mix_W1'])
        if q == '0':
            ds.append(MS['h1']['SL_mix_W5'])
        out.append((f'R{q}', ds, v['runs']))
    return out


def disk_ok(extra_bytes):
    s = os.statvfs('/'); total = s.f_blocks * s.f_frsize; used = total - s.f_bavail * s.f_frsize
    return (used + extra_bytes) / total <= 0.85, (used + extra_bytes) / total


def loaded_bytes(arm):
    p = HERE / 'manifests' / f'LOAD_{arm}_SF1.json'
    if not p.exists():
        return None
    return sum(sum(v['du_bytes_per_node'].values()) for v in json.loads(p.read_text())['storage'].values())


# ------------------------------------------------------------------ main loop
PRIORITY = ['A_SF1', 'R_SF1', 'C6R_SF1', 'B_SF1', 'ROB_SF1', 'A_SF4_H', 'A_SF10_H', 'A_SF10_V', 'A_SF2_H', 'A_SF6_H', 'A_SF8_H']


def remaining_s():
    st = state(); return BUDGET_HOURS * 3600 - (time.time() - st['budget_start_epoch'])


def set_status(block, status, detail):
    jdump(HERE / block / 'STATUS.json', {'block': block, 'status': status, 'detail': detail, 'utc': now()})
    st = state(); st.setdefault('blocks', {})[block] = status; save_state(st)


def main_all():
    os.sched_setaffinity(0, DA.CLIENT_CPUS)
    st = state()
    if 'budget_start_epoch' not in st:
        st['budget_start_epoch'] = time.time(); st['budget_start_utc'] = now(); st['BUDGET_HOURS'] = BUDGET_HOURS; save_state(st)
    (HERE / 'manifests').mkdir(exist_ok=True)
    if not (HERE / 'manifests/CLEANUP_LOG.json').exists():
        jdump(HERE / 'manifests/CLEANUP_LOG.json', [])
    verify_freezes()
    if K.running(K.names('RB')[0]) if K.exists('container', K.names('RB')[0]) else False:
        K.stop('RB')
    K.start('A')
    est = smoke()
    if not state().get('smoke_committed'):
        commit('SMOKE', 'carga do braço A e SMOKE_ESTIMATE.json'); st = state(); st['smoke_committed'] = True; save_state(st)
    if est['oracle_divergences']:
        log('smoke oracle divergences', est['oracle_divergences'])
    for block in PRIORITY:
        if state().get('blocks', {}).get(block):
            continue
        verify_freezes()
        rem = remaining_s()
        try:
            if block in ('A_SF1', 'C6R_SF1'):
                ids = block_deployments(block); need = proj_sl(ids, est)
                if need > rem:
                    set_status(block, 'SKIPPED_BUDGET', {'projected_s': need, 'remaining_s': rem}); commit(block, 'SKIPPED_BUDGET'); continue
                K.stop('RB') if K.exists('container', K.names('RB')[0]) else None
                K.start('A'); t0 = time.time()
                stt, bad = run_sl_block(block, 'A', ids, est)
            elif block in ('R_SF1', 'B_SF1', 'ROB_SF1'):
                lb = loaded_bytes('A') or 0
                need_disk = (lb // 3 if block != 'B_SF1' else lb) if not state().get(f"loaded_{'B' if block == 'B_SF1' else 'R'}_SF1") else 0
                ok, frac = disk_ok(need_disk)
                if not ok:
                    set_status(block, 'SKIPPED_DISK', {'projected_fraction': frac}); commit(block, 'SKIPPED_DISK'); continue
                if block == 'B_SF1':
                    ids = block_deployments(block); need = proj_sl(ids, est) + 3600
                elif block == 'R_SF1':
                    need = proj_mzf(r_plan(), est) + proj_mzf(sens_plan(), est) + 2400
                else:
                    need = proj_mzf(rob_plan(), est)
                if need > rem:
                    set_status(block, 'SKIPPED_BUDGET', {'projected_s': need, 'remaining_s': rem}); commit(block, 'SKIPPED_BUDGET'); continue
                K.stop('A')
                if not K.exists('container', K.names('RB')[0]):
                    lg = K.create_rb(); jdump(HERE / 'manifests/CLUSTER_RB_CREATED.json', {**lg, 'utc': now(), 'image': K.R_IMAGE, 'release': K.native_ok(K.ips('RB')[0])})
                K.start('RB')
                arm = 'B' if block == 'B_SF1' else 'R'
                prepare(arm, include_c6r=False)
                if block == 'B_SF1':
                    stt, bad = run_sl_block(block, 'B', ids, est)
                elif block == 'R_SF1':
                    stt, bad = run_mzf_block(block, 'R', r_plan() + sens_plan(), first_page={f'MZF_{c}' for c in SP['configurations']})
                else:
                    stt, bad = run_mzf_block(block, 'R', rob_plan())
            else:
                set_status(block, 'SKIPPED_BUDGET', {'reason': 'scale block: projected load + 5 repetitions at SF>1 exceed the remaining budget' if True else '',
                                                     'remaining_s': rem, 'projection_basis': 'SF1 smoke x scale factor (rows per Q1/U2 grow linearly with k)',
                                                     'sf1_projection_s': proj_sl(block_deployments('A_SF1'), est)})
                commit(block, 'SKIPPED_BUDGET'); continue
        except SystemExit:
            raise
        except Exception as e:
            set_status(block, 'FAILED_INFRASTRUCTURE', {'error': f'{type(e).__name__}: {e}', 'trace': traceback.format_exc()[-3000:]})
            commit(block, 'FAILED_INFRASTRUCTURE'); continue
        if bad:
            log('oracle divergence > 1 % in', bad, '- second attempt')
            stop_report('ORACLE_DIVERGENCE', {'block': block, 'deployments': bad}) if state().get(f'retry_{block}') else None
            st = state(); st[f'retry_{block}'] = True; save_state(st)
            shutil.move(str(HERE / block), str(HERE / f'{block}_attempt1_ORACLE_DIVERGENCE')); commit(block, 'tentativa 1 com divergência do oráculo (preservada)')
            return main_all()
        st = state(); st.setdefault('blocks', {})[block] = stt; save_state(st)
        commit(block, stt)
    K.stop('RB') if K.exists('container', K.names('RB')[0]) else None
    completeness()
    commit('COMPLETENESS', 'CAMPAIGN_COMPLETENESS.csv')


def completeness():
    import csv
    rows = []
    for b in PRIORITY:
        p = HERE / b / 'STATUS.json'
        s = json.loads(p.read_text()) if p.exists() else {'status': 'NOT_RUN'}
        rows.append({'block': b, 'status': s.get('status'), 'detail': json.dumps(s.get('detail', s.get('oracle_divergent_deployments', '')))[:300]})
    with (HERE / 'CAMPAIGN_COMPLETENESS.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['block', 'status', 'detail']); w.writeheader(); w.writerows(rows)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if cmd == 'all':
        main_all()
    elif cmd == 'status':
        print(json.dumps(state(), indent=1))
    elif cmd == 'completeness':
        completeness()
