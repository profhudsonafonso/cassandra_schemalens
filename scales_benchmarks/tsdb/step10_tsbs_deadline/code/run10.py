"""TSBS-DL-1.0 campaign executor (machine A): pilot S1 (FASE A3) and S2 (FASE A4); re-entrant per repetition.

    python run10.py load    --scale S1|S2 --tag d10a01          # Step 6 bounded-memory loader + exhaustive validation (8 variants)
    python run10.py oracle  --scale S1|S2                       # D8: expected answers + baseline metadata (batch oracle)
    python run10.py measure --scale S1|S2 --tag d10a01 --rounds 6 --deadline 30 --reps 5 --cohorts natural,aligned --run pilot_S1

Unchanged from Step 7 (imported, not copied): cluster adapter (3 contact points, TokenAware(DCAware dc1), LOCAL_QUORUM,
NTS dc1:3), cold restart, flush gate, isolation guard + infrastructure checks (swap, OOM, JVM pause > 5 s, 3 nodes UN),
frozen design objects, QueryPlans, V3 routes, keyspace naming, class/variant schedule (seeded shuffle, reversed on even
rounds), Step 6 loader and exhaustive validation. New (TSBS-DL-1.0): logical deadline (deadline10), D8 post-window oracle
check against the precomputed batch oracle, D9 one warm-up round under the deadline, per-phase timers, drain off the clock,
raw columns protocol_version / machine_id / cohort_scope / deviation_ids, INBOX/MEASURING during each window, HTML monitor.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import pickle
import random
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
S10 = HERE.parent
sys.path.insert(0, str(HERE))
import lib10 as L  # noqa: E402
import deadline10 as D  # noqa: E402
import oracle10 as O  # noqa: E402

REPO = L.REPO; TSD = L.TS
STEP7 = TSD / 'step07_performance'
sys.path.insert(0, str(STEP7))
import run7 as R7  # noqa: E402  (frozen Step 7 runner: imports the Step 5 adapter, Step 6 loader/validator, cassandra_env)

KE, C4, E, LD, V6 = R7.KE, R7.C4, R7.E, R7.LD, R7.V6
TSV = REPO / 'tsbs/v2_protocolo_v1'
for p in (TSV / 'frozen_design', TSV / 'tsbs_v1', TSD / 'step04_single_node'):
    sys.path.insert(0, str(p))
import measure as M  # noqa: E402  (frozen TSBS harness: ks_name, compare)
import freeze as F2  # noqa: E402
from tsbs_instances import bind_instances  # noqa: E402
from methodology.tsbs.stage5.runtime import bind_read_requests, execute_mock_rows  # noqa: E402

NODES = KE.NAMES
ABORT = S10 / 'manifests/ABORT.flag'
DATA = {s: REPO / (f'scales_benchmarks_data/tsbs_nested/{s}-N/tsbs_cpu_only_cassandra_double.txt.gz' if s != 'S3'
                   else 'scales_benchmarks_data/tsbs/S3/dataset/tsbs_cpu_only_cassandra_double.txt.gz') for s in ('S0', 'S1', 'S2', 'S3')}
ALIASES = {'H1': 'H_b232019d3428', 'H2': 'H_a3de37f3ff0e', 'H3': 'H_86ec1f5bf644', 'H4': 'H_b9a08f03123b', 'H5': 'H_4829284e27af',
           'Raw': 'H_4c07db3d50ba', 'B': 'B_tsbs_series_bigint', 'H1-AA': 'H_b232019d3428_aa'}
LABELS = list(ALIASES.values())
ALIAS_OF = {v: k for k, v in ALIASES.items()}
DEVIATIONS = 'D1;D2;D3;D8;D9;D11;D12'
SEED_BASE = 20261210                    # TSBS-DL-1.0 measurement seed base (new protocol; Step 7 seeds are not reused)
INTERVAL_S = 600
RAW_COLS = ['protocol_version', 'machine_id', 'cohort_scope', 'deviation_ids', 'scale', 'run', 'rep', 'attempt', 'phase', 'round',
            'cohort', 'template', 'query_class', 'instance_id', 'variant', 'alias', 'position', 'status', 'elapsed_s', 'capped_s',
            'censored', 'overrun_s', 'deadline_s', 'error', 'cql_requests', 'cql_statements', 'pages', 'route', 'drain_s', 'utc']


def variants():
    v3 = json.loads((REPO / 'tsbs/v3_unified/PREREGISTRATION_V3.json').read_text())
    by = {v['label']: v for v in v3['variants']}
    return [by[l] for l in LABELS]


def design():
    _d, plans, writes = F2.design_objects()
    deps = {v['deployment_id']: {'deployment_id': v['deployment_id'], 'candidate_ids': v.get('candidates'), 'v3_routes': v.get('v3_routes')}
            for v in variants() if v['kind'] in ('cover', 'aa_replica')}
    return deps, plans, writes


def setup(run_dir):
    run_dir.mkdir(parents=True, exist_ok=True)
    logs = run_dir / 'adapter_logs'
    KE.patch_driver(logs); KE.apply(E, C4, str(ABORT)); R7.extend_guard()
    KE.patch_driver = lambda *a, **k: None      # loader6._connect re-patches on every call (nested wrappers -> RecursionError)
    fz = json.loads(R7.FZ.read_text()); R7.loading_policy(fz)
    return logs, fz


def ks_names(tag):
    return {l: M.ks_name(tag, l) for l in LABELS}


# ------------------------------------------------------------------ load (Step 6 loader + exhaustive validation)
def load(scale, tag):
    out = S10 / f'load_{scale}'; logs, fz = setup(out)
    rec = L.jload(out / 'LOAD.json', {'scale': scale, 'tag': tag, 'keyspaces': {}})
    os.sched_setaffinity(0, {8, 9, 10, 11})
    KE.K.wait_healthy()
    for v in variants():
        ks = M.ks_name(tag, v['label'])
        if rec['keyspaces'].get(ks, {}).get('validation_status') == 'PASS':
            continue
        C4.disk_gate(int(fz['disk_gate_bytes']['tsbs'][scale]), out / 'disk_checks.jsonl', f'before load {ks}')
        report = []
        t0 = time.time(); R7.load_and_validate('tsbs', v, scale, ks, logs, report)
        r = report[-1]; r['seconds_load_plus_validation'] = round(time.time() - t0, 1); r['utc'] = L.now()
        rec['keyspaces'][ks] = r; L.jdump(out / 'LOAD.json', rec)
        print('loaded', v['label'], r['writes'], r['load_seconds'], r['validation_status'], flush=True)
    names = list(ks_names(tag).values())
    E.flush('cluster', names); E.wait_compactions('cluster')
    st = E.tablestats('cluster', names)
    rec['storage_tables'] = [{'keyspace': k[0], 'table': k[1], **x} for k, x in sorted(st.items())]
    rec['physical_storage'] = KE.cluster_physical_storage('cluster', names)
    rec['finished_utc'] = L.now(); L.jdump(out / 'LOAD.json', rec)
    print('LOAD DONE', scale, len(rec['keyspaces']), flush=True)


# ------------------------------------------------------------------ D8: precomputed oracle
def oracle(scale):
    out = S10 / f'oracle_{scale}'; out.mkdir(parents=True, exist_ok=True)
    t0 = time.time(); meta = {}
    for _ in O.stream_points(DATA[scale], meta):
        pass
    inst, rep = bind_instances(json.loads((TSV / 'data/query_instances.json').read_text()), meta['hostnames'])
    L.jdump(out / 'BOUND_INSTANCES.json', inst)
    ans, meta2 = O.precompute(DATA[scale], inst)
    O.dump_gz(out / 'EXPECTED.json.gz', ans); O.dump_gz(out / 'META.json.gz', O.meta_for_json(meta2))
    L.jdump(out / 'ORACLE_MANIFEST.json', {'scale': scale, 'data': str(DATA[scale].relative_to(REPO)), 'data_sha256': meta2['source_sha256'],
                                          'instances': len(inst), 'binding': rep, 'expected_sha256': L.sha(out / 'EXPECTED.json.gz'),
                                          'meta_sha256': L.sha(out / 'META.json.gz'), 'seconds': round(time.time() - t0, 1),
                                          'oracle': 'oracle10 batch (D8), validated vs frozen oracle (manifests/ORACLE_EQUIVALENCE_*.json)',
                                          'utc': L.now()})
    print('ORACLE', scale, len(inst), round(time.time() - t0, 1), 's', flush=True)


# ------------------------------------------------------------------ measurement
class Monitor:
    """Writes monitor/index.html (+ status.json) every 30 s from the run state."""

    def __init__(self, run_dir, info):
        self.run_dir = run_dir; self.info = info; self.stop = threading.Event(); self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop.wait(30):
            try:
                write_monitor(self.run_dir, self.info)
            except Exception:                  # noqa: BLE001  the monitor never stops the campaign
                pass


def readstage_idle():
    ok = True
    for n in NODES:
        out = subprocess.run(['docker', 'exec', n, 'nodetool', 'tpstats'], capture_output=True, text=True, timeout=120).stdout
        for line in out.splitlines():
            if line.startswith('ReadStage'):
                f = line.split(); ok &= (f[1] == '0' and f[2] == '0')
    return ok


def measuring(on):
    f = L.INBOX / 'MEASURING'
    L.INBOX.mkdir(parents=True, exist_ok=True)
    if on:
        f.write_text(L.now() + '\n')
    elif f.exists():
        f.unlink()


def measure(a):
    scale, tag, R, T, reps = a.scale, a.tag, a.rounds, float(a.deadline), a.reps
    cohorts = a.cohorts.split(','); scope = 'natural+aligned' if len(cohorts) == 2 else cohorts[0]
    run_dir = S10 / 'runs' / a.run; logs, fz = setup(run_dir)
    man_p = run_dir / 'RUN.json'
    man = L.jload(man_p, {'run': a.run, 'scale': scale, 'tag': tag, 'rounds': R, 'deadline_s': T, 'reps': reps, 'cohorts': cohorts,
                          'protocol_version': L.PROTOCOL_VERSION, 'machine_id': L.MACHINE_ID, 'deviation_ids': DEVIATIONS,
                          'seed_base': SEED_BASE, 'warmup_rounds': 1, 'created_utc': L.now(), 'repetitions': {}, 'status': 'RUNNING'})
    for k, v in (('rounds', R), ('deadline_s', T), ('reps', reps), ('cohorts', cohorts), ('tag', tag), ('scale', scale)):
        if man[k] != v:
            raise SystemExit(f'resume with different {k}: {man[k]} != {v}')
    if a.freeze:
        fzp = Path(a.freeze); man['protocol_freeze'] = {'path': str(fzp.relative_to(REPO)), 'sha256': L.sha(fzp)}
    L.jdump(man_p, man)
    os.sched_setaffinity(0, {8, 9, 10, 11})
    orc = S10 / f'oracle_{scale}'
    inst = [i for i in json.loads((orc / 'BOUND_INSTANCES.json').read_text()) if i['cohort'] in cohorts]
    expected = O.load_gz(orc / 'EXPECTED.json.gz'); meta = O.meta_from_json(O.load_gz(orc / 'META.json.gz'))
    deps, plans, _w = design()
    vmap = {v['label']: v for v in variants()}
    isbase = {l: vmap[l]['kind'] == 'baseline' for l in LABELS}
    dep_of = {l: deps.get(vmap[l]['deployment_id']) for l in LABELS}
    names = ks_names(tag)
    classes = sorted({(i['cohort'], i['query_id']) for i in inst})
    by_class = {c: [i for i in inst if (i['cohort'], i['query_id']) == c] for c in classes}
    raw_p = run_dir / 'raw_records.csv'; info = {'man_p': man_p, 'raw_p': raw_p, 'total_ops': reps * R * len(classes) * len(LABELS), 'T': T}
    mon = subprocess.Popen([sys.executable, str(HERE / 'monitor10.py'), str(run_dir / 'monitor.csv'), str(ABORT)],
                           stdout=subprocess.DEVNULL, stderr=open(run_dir / 'monitor.err', 'a'))
    mh = Monitor(run_dir, info); mh.t.start()
    interruptions = L.jload(run_dir / 'INTERRUPTIONS.json', [])
    try:
        for rep in range(1, reps + 1):
            if man['repetitions'].get(str(rep), {}).get('status') == 'VALID':
                continue
            prior = man['repetitions'].get(str(rep), {}).get('attempts', [])
            if prior and prior[-1].get('status') == 'RUNNING':
                prior[-1]['status'] = 'INTERRUPTED'; interruptions.append({'rep': rep, 'attempt': prior[-1]['attempt'], 'utc': L.now(),
                                                                            'note': 'process ended inside the window; window discarded and repeated'})
                L.jdump(run_dir / 'INTERRUPTIONS.json', interruptions)
            for attempt in range(len(prior) + 1, len(prior) + 4):
                ok = window(rep, attempt, man, man_p, run_dir, raw_p, scale, scope, R, T, classes, by_class, expected, meta, plans,
                            dep_of, isbase, names)
                if ok:
                    break
            else:
                man['repetitions'][str(rep)]['status'] = 'FAILED_INFRASTRUCTURE'; L.jdump(man_p, man)
                raise RuntimeError(f'rep {rep}: three invalid windows')
        man['status'] = 'COMPLETE'; man['finished_utc'] = L.now(); L.jdump(man_p, man)
    except BaseException as exc:                # noqa: BLE001
        man['status'] = 'FAILED' if not isinstance(exc, KeyboardInterrupt) else 'INTERRUPTED'
        man['error'] = repr(exc); man['traceback'] = traceback.format_exc(); L.jdump(man_p, man); raise
    finally:
        measuring(False)
        Path(str(run_dir / 'monitor.csv') + '.stop').touch(); mh.stop.set()
        try:
            mon.wait(timeout=180)
        except Exception:                        # noqa: BLE001
            mon.kill()
        write_monitor(run_dir, info)


def window(rep, attempt, man, man_p, run_dir, raw_p, scale, scope, R, T, classes, by_class, expected, meta, plans, dep_of, isbase, names):
    from cassandra.cluster import Cluster
    reprec = man['repetitions'].setdefault(str(rep), {'attempts': [], 'status': 'RUNNING'})
    att = {'attempt': attempt, 'status': 'RUNNING', 'started_utc': L.now(), 'timers_s': {}}; reprec['attempts'].append(att); L.jdump(man_p, man)
    tm = att['timers_s']; t = time.time()
    tm['cold_restart'] = round(E.restart('cluster', 9042), 1)
    t = time.time(); gate = E.flush_gate('cluster', list(names.values())); tm['flush_gate'] = round(time.time() - t, 1)
    if not gate['passed']:
        raise AssertionError('flush gate failed ' + json.dumps(gate['violations'])[:300])
    cluster = Cluster(['127.0.0.1'], port=9042)
    sess = {l: D.DLSession(cluster.connect(names[l]), names[l]) for l in LABELS}
    t = time.time()
    for l in LABELS:                            # untimed: prepare every statement of every route
        if isbase[l]:
            sess[l].prepare('SELECT timestamp_ns,value FROM baseline_series_bigint WHERE series_id=? AND timestamp_ns >=? AND timestamp_ns <?')
            continue
        for c in classes:
            for i in by_class[c]:
                for cql in {r['cql'] for r in bind_read_requests(plans[dep_of[l]['v3_routes'][i['instance_key']]], **i['params'])}:
                    sess[l].prepare(cql)
    tm['prepare'] = round(time.time() - t, 1)
    rng = random.Random(SEED_BASE + 1000 * rep + attempt)
    spill_p = run_dir / 'responses' / f'rep{rep}_attempt{attempt}.pkl.gz'; spill_p.parent.mkdir(exist_ok=True)
    buf = []; drains = 0.0

    def one(phase, rnd, c, inst, l, pos, fh):
        nonlocal drains
        r = D.timed_query(sess[l], dep_of[l], inst, plans, meta, INTERVAL_S, isbase[l], T, bind_read_requests, execute_mock_rows)
        dr = None
        if r['status'] != 'completed':
            dr = D.drain(sess[l].session, readstage_idle); drains += dr['seconds']   # off the logical latency
        row = {'protocol_version': L.PROTOCOL_VERSION, 'machine_id': L.MACHINE_ID, 'cohort_scope': scope, 'deviation_ids': DEVIATIONS,
               'scale': scale, 'run': man['run'], 'rep': rep, 'attempt': attempt, 'phase': phase, 'round': rnd, 'cohort': c[0],
               'template': c[1], 'query_class': f'{c[0][0].upper()}{c[1]}', 'instance_id': inst['instance_key'], 'variant': l,
               'alias': ALIAS_OF[l], 'position': pos, 'status': r['status'], 'elapsed_s': round(r['elapsed_s'], 6),
               'capped_s': round(r['capped_s'], 6) if r['status'] in ('completed', 'timeout') else '', 'censored': r['censored'],
               'overrun_s': round(r['overrun_s'], 6), 'deadline_s': T, 'error': r['error'] or '', 'cql_requests': r['cql_requests'],
               'cql_statements': r['cql_statements'], 'pages': r['pages'], 'route': r['route'] or '', 'drain_s': dr['seconds'] if dr else '',
               'utc': L.now()}
        pickle.dump((len(buf), inst['instance_key'], r['result']), fh, protocol=pickle.HIGHEST_PROTOCOL)
        buf.append(row)

    t0 = time.time(); measuring(True)
    try:
        with gzip.open(spill_p, 'wb', compresslevel=1) as fh, E.IsolationGuard(9042, list(names.values()), 15.0) as guard:
            tw = time.time()
            for c in classes:                  # D9: one warm-up round under the deadline (instance 0 of every class)
                for pos, l in enumerate(LABELS, 1):
                    one('warmup', 0, c, by_class[c][0], l, pos, fh)
            tm['warmup'] = round(time.time() - tw, 1); tw = time.time()
            for rnd in range(1, R + 1):        # frozen schedule: seeded class order, seeded variant order reversed on even rounds
                corder = list(classes); rng.shuffle(corder)
                for c in corder:
                    inst = by_class[c][(rnd - 1) % len(by_class[c])]
                    order = list(LABELS); rng.shuffle(order)
                    if rnd % 2 == 0:
                        order.reverse()
                    for pos, l in enumerate(order, 1):
                        one('timed', rnd, c, inst, l, pos, fh)
                att['progress'] = {'round': rnd, 'of': R, 'rows': len(buf)}; L.jdump(man_p, man)
            tm['timed_rounds'] = round(time.time() - tw, 1)
    finally:
        measuring(False)
        cluster.shutdown()
    tm['window'] = round(time.time() - t0, 1); tm['drain_total'] = round(drains, 1)
    g = guard.report()
    att['isolation_guard'] = {k: g[k] for k in ('passed', 'samples', 'window_seconds', 'compaction_history_new_rows')}
    att['infrastructure'] = g.get('infrastructure')
    # D8: post-window oracle check of EVERY completed response (warm-up included); partial answers are never successes
    t = time.time(); bad = 0
    from methodology.tsbs.stage9.benchmark import compare_values
    with gzip.open(spill_p, 'rb') as fh:
        while True:
            try:
                k, key, res = pickle.load(fh)
            except EOFError:
                break
            row = buf[k]
            if row['status'] == 'completed':
                try:
                    compare_values(expected[key], res, rel_tol=1e-9, abs_tol=1e-8); row['status'] = 'completed_correct'
                except AssertionError as e:
                    row['status'] = 'incorrect'; row['error'] = f'oracle mismatch: {str(e)[:200]}'; bad += 1
    tm['oracle_check'] = round(time.time() - t, 1)
    att['spill'] = {'path': str(spill_p.relative_to(REPO)), 'sha256': L.sha(spill_p)}
    att['status_counts'] = {s: sum(1 for r in buf if r['status'] == s and r['phase'] == 'timed') for s in
                            ('completed_correct', 'incorrect', 'timeout', 'error', 'infra_failure')}
    att['incorrect_total'] = bad; att['finished_utc'] = L.now()
    if g['passed']:
        new = not raw_p.exists()
        with raw_p.open('a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=RAW_COLS)
            if new:
                w.writeheader()
            w.writerows(buf)
        att['status'] = 'VALID'; man['repetitions'][str(rep)]['status'] = 'VALID'
    else:
        d = run_dir / 'discarded'; d.mkdir(exist_ok=True)
        with (d / f'rep{rep}_attempt{attempt}.csv').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=RAW_COLS); w.writeheader(); w.writerows(buf)
        att['status'] = 'DISCARDED_GUARD'
    L.jdump(man_p, man)
    print('WINDOW', man['run'], 'rep', rep, 'attempt', attempt, att['status'], att['status_counts'], tm, flush=True)
    if bad:
        L.event('P2_INCORRECT_RESPONSE', run=man['run'], rep=rep, attempt=attempt, n=bad)
    return g['passed']


# ------------------------------------------------------------------ HTML monitor
def write_monitor(run_dir, info):
    man = L.jload(info['man_p'], {}); rows = []
    if info['raw_p'].exists():
        with info['raw_p'].open() as f:
            rows = [r for r in csv.DictReader(f) if r['phase'] == 'timed']
    import metrics10 as MX
    done = len(rows); total = info['total_ops']
    per = {}
    for l in LABELS:
        rs = [{**r, 'capped_s': float(r['capped_s']) if r['capped_s'] else None} for r in rows if r['variant'] == l]
        if rs:
            c = MX.cell(rs, info['T']); per[ALIAS_OF[l]] = c
    atts = [(rep, a) for rep, x in man.get('repetitions', {}).items() for a in x.get('attempts', [])]
    t_valid = [a['timers_s'].get('window', 0) + a['timers_s'].get('cold_restart', 0) for _, a in atts if a.get('status') == 'VALID']
    reps_left = man.get('reps', 0) - sum(1 for x in man.get('repetitions', {}).values() if x.get('status') == 'VALID')
    eta_h = (sum(t_valid) / len(t_valid) * reps_left / 3600) if t_valid else None
    mon_csv = run_dir / 'monitor.csv'; last = {}
    if mon_csv.exists():
        lines = mon_csv.read_text().splitlines()
        if len(lines) > 1:
            hdr = lines[0].split(','); last = {n: dict(zip(hdr, l.split(','))) for l in lines[-6:] for n in [l.split(',')[1]]}
    disk = os.statvfs(str(REPO)); free_gb = disk.f_bavail * disk.f_frsize / 1e9
    trs = ''.join(f"<tr><td>{a}</td><td>{c['N']}</td><td>{c['QCR']:.1f}</td><td>{c['TR']:.1f}</td><td>{c['ER']:.1f}</td>"
                  f"<td>{c['CML_s'] if c['CML_s'] is None else round(c['CML_s'], 3)}</td><td>{c['p95_capped_s'] if c['p95_capped_s'] is None else round(c['p95_capped_s'], 3)}"
                  f"{' (censurado)' if c['p95_censored'] else ''}</td></tr>" for a, c in per.items())
    win = ''.join(f"<tr><td>{rep}</td><td>{a['attempt']}</td><td>{a.get('status')}</td><td>{a['timers_s'].get('window', '')}</td>"
                  f"<td>{(a.get('infrastructure') or {}).get('passed', '')}</td><td>{json.dumps(a.get('status_counts', a.get('progress', {})))}</td></tr>"
                  for rep, a in atts)
    node = ''.join(f"<tr><td>{n}</td><td>{d.get('swap_bytes', '')}</td><td>{d.get('gc_max_ms_interval', '')}</td><td>{d.get('pending_compactions', '')}</td>"
                   f"<td>{d.get('heap_used_mb', '')}</td></tr>" for n, d in last.items())
    html = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta http-equiv="refresh" content="30">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Monitor TSBS-DL</title>
<style>:root{{--bg:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#d2d2d7}}@media (prefers-color-scheme:dark){{:root{{--bg:#161618;--fg:#f5f5f7;--mut:#a1a1a6;--line:#3a3a3c}}}}
body{{background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif;margin:16px;max-width:1100px}}table{{border-collapse:collapse;width:100%;margin:8px 0 20px}}
td,th{{border-bottom:1px solid var(--line);padding:4px 8px;text-align:left;font-variant-numeric:tabular-nums}}th{{color:var(--mut);font-weight:600}}.mut{{color:var(--mut)}}</style></head><body>
<h1>{man.get('run')} — TSBS-DL-1.0, máquina {L.MACHINE_ID}, {man.get('scale')}</h1>
<p class="mut">Atualizado {L.now()} · deadline {info['T']} s · {man.get('rounds')} rodadas · coortes {','.join(man.get('cohorts', []))} · status {man.get('status')}</p>
<p><b>Progresso:</b> {done}/{total} consultas cronometradas válidas ({100 * done / max(total, 1):.1f} %) · ETA ≈ {'' if eta_h is None else f'{eta_h:.1f} h'} · disco livre {free_gb:.0f} GB</p>
<h2>QCR / TR por variante (janelas válidas)</h2><table><tr><th>variante</th><th>N</th><th>QCR %</th><th>TR %</th><th>erros %</th><th>CML s</th><th>p95 limitado s</th></tr>{trs}</table>
<h2>Janelas</h2><table><tr><th>rep</th><th>tentativa</th><th>status</th><th>janela s</th><th>infra OK</th><th>contagens</th></tr>{win}</table>
<h2>Nós (última amostra do monitor)</h2><table><tr><th>nó</th><th>swap bytes</th><th>pausa GC máx (ms)</th><th>compactações pendentes</th><th>heap MB</th></tr>{node}</table>
</body></html>"""
    out = S10 / 'monitor'; out.mkdir(exist_ok=True)
    (out / 'index.html').write_text(html); (run_dir / 'monitor.html').write_text(html)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['load', 'oracle', 'measure'])
    ap.add_argument('--scale', required=True); ap.add_argument('--tag'); ap.add_argument('--rounds', type=int); ap.add_argument('--deadline', type=float)
    ap.add_argument('--reps', type=int, default=5); ap.add_argument('--cohorts', default='natural,aligned'); ap.add_argument('--run')
    ap.add_argument('--freeze')
    a = ap.parse_args()
    {'load': lambda: load(a.scale, a.tag), 'oracle': lambda: oracle(a.scale), 'measure': lambda: measure(a)}[a.cmd]()
