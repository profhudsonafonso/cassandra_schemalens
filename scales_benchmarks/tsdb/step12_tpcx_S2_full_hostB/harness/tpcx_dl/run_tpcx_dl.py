"""TPCX-DL-1.1 runner (machines B and D; = 1.0 + D2* universe completion, D13 reuse, source_campaign column, P3 check): concurrent ingestion + deadline-bounded reads on the Step 7 RF3 cluster.

    python -B run_tpcx_dl.py --scale S0|S1|S2|S3 --mode correctness|campaign --out DIR [--reps N] [--freeze FILE] [--p3-hours H]

Inherited UNCHANGED from the frozen TPCx protocol (tpcx_v1/measure.py + Step 4/7 registration): workload (2x... stations of
the scale x 3 sensors, 130 seed + 500 bench steps, 120 reads at the frozen post-commit checkpoints, 2 read threads, watermark
probes, closed-form oracle), frozen designs/DDL/read and write plans, cold restart of the 3 nodes before every repetition,
counterbalanced order (permutation per repetition pair from Random(measurement_seed_base + pair), reversed on even reps),
fresh run keyspace per (rep, variant, attempt), frozen seed verification, flush gate, 10 warm-up reads, max 3 attempts.
New (declared): D1 deadline, D2* 8 variants (1.1; 1.0 had D2 = 6), D4 maintenance-admission guard, D5 batched outbox, D6 seed snapshot restore,
D7 drop of completed run keyspaces, paginated full audit, phase timers, protocol/machine columns, resume per run.
correctness mode = the frozen smoke workload (40 bench steps, 12 reads, 2 warm-ups), 1 repetition, all variants.
An 'incorrect' answer stops the campaign (P2). Timeouts are results (R6); nothing is retried because of a timeout.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import random
import shutil
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import env_setup as ES  # noqa: E402

INBOX = Path(os.environ.get('TPCXDL_INBOX', '/home/hudson_sudo/Documents/schemalens/schemalens_cassandra/inbox'))   # machine-specific via env
DEADLINE_S = 10.0
SEED_BASE = 20261125                      # Step 4 / Step 7 TPCx measurement_seed_base
RAW_COLS = ['protocol_version', 'machine_id', 'deviation_ids', 'cohort_scope', 'scale', 'mode', 'rep', 'order_position', 'variant',
            'attempt', 'query_index', 'status', 'latency_ms', 'elapsed_at_stop_ms', 'capped_latency_ms', 'deadline_ms', 'drain_ms',
            'cql_requests', 'cql_requests_started', 'pages', 'result_rows', 'watermark_step', 'completed_during_ingestion', 'oracle_ok',
            'error', 'window_passed', 'source_campaign']
OTHER_CAMPAIGN_CONTAINERS = ['sl_s10_cass_b', 'sl_s10_iotdb_a']   # the Step 10 IoTDB-reference containers of this host must stay down


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic(p, obj):
    tmp = Path(str(p) + '.tmp'); tmp.write_text(json.dumps(obj, indent=1, default=str) + '\n'); os.replace(tmp, p)


def short(label):
    return label.replace('b_tpcx_logical_raw', 'base').replace('h_', 'h')


def order_for(rep, labels, seed_base=SEED_BASE):
    pair = (rep + 1) // 2
    p = list(labels); random.Random(seed_base + pair).shuffle(p)
    return p if rep % 2 == 1 else list(reversed(p))


class Campaign:
    def __init__(self, scale, mode, out, reps, deadline_s, freeze, p3_hours=None):
        self.p3_hours = p3_hours
        self.scale, self.mode, self.out, self.deadline = scale, mode, out, deadline_s
        self.KE, self.C4, self.E, self.CP, self.M = ES.setup(out / 'adapter_logs')
        from methodology.tpcx_iot.stage9.experiment import CassandraClient
        self.Client = CassandraClient
        import dl_core as D, maintenance as MG, seedstate as SS
        self.D, self.MG, self.SS = D, MG, SS
        self.comp, self.reads, self.writes, self.ddl = self.M.designs()
        reg = json.loads((ES.V2 / 'PREREGISTRATION_TPCX_V1.json').read_text())
        byl = {v['label']: v for v in reg['variants']}
        self.variants = [byl[l] for l in [v['label'] for v in reg['variants']] if l in ES.VARIANTS]   # PREREG order, 8 variants (1.1)
        assert [v['label'] for v in self.variants] == [l for l in [v['label'] for v in reg['variants']] if l in ES.VARIANTS] and len(self.variants) == len(ES.VARIANTS) == 8
        self.labels = [v['label'] for v in self.variants]
        W = dict(self.CP.WORKLOAD); W['stations'] = ES.STATIONS[scale]
        if mode == 'correctness':
            W.update(bench_steps=40, read_operations=12, warmup_reads=2)          # frozen smoke parameters
        self.W = W
        self.reps = 1 if mode == 'correctness' else reps
        self.freeze = freeze
        self.tag = hashlib.sha256(f'{scale}{mode}{out}'.encode()).hexdigest()[:4]
        self.state_path = out / 'CAMPAIGN_STATE.json'
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {
            'scale': scale, 'mode': mode, 'tag': self.tag, 'created_utc': now(), 'seeds': {}, 'runs': {}, 'workload': W,
            'deadline_s': deadline_s, 'reps': self.reps, 'labels': self.labels, 'protocol_version': D.PROTOCOL_VERSION,
            'machine_id': ES.MACHINE_ID, 'deviation_ids': D.DEVIATION_IDS, 'freeze_sha256': freeze}
        self.tag = self.state['tag']

    # ---------------------------------------------------------------------------------------------------- helpers
    def save(self):
        atomic(self.state_path, self.state)

    def status(self, **kw):
        kw['utc'] = now(); print(json.dumps(kw, default=str), flush=True)
        with (self.out / 'events.jsonl').open('a') as f:
            f.write(json.dumps(kw, default=str) + '\n')
        st = {'scale': self.scale, 'mode': self.mode, 'reps': self.reps, 'labels': self.labels, 'runs_total': self.reps * len(self.labels),
              'runs_done': sum(1 for r in self.state['runs'].values() if r.get('status') == 'DONE'), 'last': kw,
              'runs': self.state['runs'], 'seeds': {k: {x: v.get(x) for x in ('status', 'seed_load_seconds')} for k, v in self.state['seeds'].items()}}
        atomic(self.out / 'monitor_status.json', st)

    def ks(self, kind, label, rep=None, attempt=None):
        base = f'tpcxdl_{self.tag}_{self.scale.lower()}'
        name = f'{base}_seed_{short(label)}' if kind == 'seed' else f'{base}_r{rep}_{short(label)}' + (f'_a{attempt}' if attempt > 1 else '')
        return self.SS.safe(name)

    def measuring(self, on):
        f = INBOX / 'MEASURING'
        if on:
            f.write_text(json.dumps({'machine_id': ES.MACHINE_ID, 'since_utc': now(), 'scale': self.scale}))
        elif f.exists():
            f.unlink()

    def disk_gate(self, need_bytes, where):
        free = shutil.disk_usage('/var/lib/docker').free
        rec = {'utc': now(), 'where': where, 'free_bytes': free, 'needed_bytes': need_bytes, 'ok': free >= need_bytes}
        with (self.out / 'disk_checks.jsonl').open('a') as f:
            f.write(json.dumps(rec) + '\n')
        if not rec['ok']:
            raise SystemExit(f'ABORT disk gate {where}: {rec}')

    # ---------------------------------------------------------------------------------------------------- seed (D5 + D6)
    def seed_variant(self, v):
        from methodology.tpcx_iot.stage9.experiment import events, verify
        lab = v['label']; s = self.state['seeds'].get(lab)
        if s and s.get('status') == 'DONE':
            return s
        if s:                                                                       # interrupted seed: new attempt name
            self.interrupt(f'seed {lab} interrupted', s)
        h = self.comp[v['deployment_id']]; W = self.W; ks = self.ks('seed', lab)
        if s:
            ks = ks + f'_x{len(self.state.get("interruptions", []))}'
        pt = self.D.PhaseTimer(); rec = {'status': 'RUNNING', 'keyspace': ks, 'started_utc': now()}
        self.state['seeds'][lab] = rec; self.save()
        self.disk_gate(5 * 1024 ** 3, f'before seed {lab}')
        client = self.Client(['127.0.0.1'], 9042)
        try:
            pt('create'); self.M.create_keyspace(client, ks, h, self.ddl)
            pt('generate'); seed = events(stations=W['stations'], sensors=W['sensors'], steps=W['seed_steps'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
            ob_path = self.out / 'seed_outboxes' / f'{short(lab)}.sqlite'
            pt('load'); ob = self.D.BatchedOutbox(ob_path); n, secs = self.D.persist_all_batched(client, h, seed, self.writes, ob); ob.close()
            pt('verify')
            if h['deployment_id'] != 'b_tpcx_logical_raw':
                verify(client, h, self.reads, seed, W['sensors'], W['stations'], strict_count=True)
            pt('flush'); self.E.flush(None, [ks]); gate = self.E.flush_gate(None, [ks])
            if not gate['passed']:
                raise AssertionError('seed flush gate failed ' + json.dumps(gate['violations'])[:300])
            pt('audit'); client.session.set_keyspace(ks)
            audit = self.D.audit_paginated(client, h, stations=W['stations'], sensors=W['sensors'], total_steps=W['seed_steps'],
                                           tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
            pt('snapshot'); snap = self.SS.snapshot(self.KE.NAMES, ks, 'seed')
        finally:
            client.close()
        rec.update(status='DONE', finished_utc=now(), seed_physical_writes=n, seed_load_seconds=round(secs, 3), snapshot=snap,
                   outbox=str(ob_path.relative_to(self.out)), outbox_sha256=self.D.sha256_file(ob_path), seed_audit=audit, phases=pt.done(),
                   tables=h['tables'])
        self.save(); self.status(phase='seed_done', variant=lab, seconds=rec['seed_load_seconds'])
        return rec

    def interrupt(self, what, rec):
        self.state.setdefault('interruptions', []).append({'utc': now(), 'what': what, 'record': rec})
        atomic(self.out / 'INTERRUPTIONS.json', self.state['interruptions']); self.save()

    # ---------------------------------------------------------------------------------------------------- one run
    def dynamic_phase(self, client, h, ledger, run_meta):
        """tpcx_v1.measure.dynamic_phase with D1 reads and D5 writes; same schedule, same probes, same pending window."""
        from methodology.tpcx_iot.stage9.experiment import events
        from methodology.tpcx_iot.stage91.experiment import make_probe, schedule_by_step
        W = self.W
        plan = self.reads[h['route']['Q_READ_2_WINDOWS']['candidate_id']]
        client.get_prepared(plan['read_cql'])
        for t in h['tables']:
            client.get_prepared(self.writes[t]['write_cql'])
        jobs = schedule_by_step(seed_steps=W['seed_steps'], bench_steps=W['bench_steps'], reads=W['read_operations'])
        inflight, finished, trace = [], [], []
        physical = source = 0
        max_pending = max(2, W['read_threads'] * 3)
        with ThreadPoolExecutor(max_workers=W['read_threads']) as pool:
            t0 = time.perf_counter_ns()
            for i in range(W['bench_steps']):
                evs = events(stations=W['stations'], sensors=W['sensors'], steps=1, first_step=W['seed_steps'] + i, tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
                physical += self.D.persist_step_batched(client, h, evs, self.writes, ledger); source += len(evs)
                step = W['seed_steps'] + i
                for j in jobs.get(i, []):
                    probe = make_probe(step, j, sensors=W['sensors'], tick_ms=W['tick_ms'])
                    trace.append([j, step, probe['sensor_name'], probe['recent'].start_ms, probe['historical'].start_ms])
                    inflight.append(pool.submit(self.D.timed_read_dl, client, plan, probe, W, self.deadline))
                    if len(inflight) >= max_pending:
                        finished.append(inflight.pop(0).result())
            t1 = time.perf_counter_ns()
            for f in inflight:
                finished.append(f.result())
        if len(finished) != W['read_operations'] or source != W['stations'] * W['sensors'] * W['bench_steps']:
            raise AssertionError('incomplete controlled workload')
        if ledger.unapplied_count(h['tables']):
            raise AssertionError('unacknowledged projection writes')
        for r in finished:
            r['completed_during_ingestion'] = r.pop('completed_ns') <= t1
        sec = (t1 - t0) / 1e9
        return finished, {'ingest_seconds': round(sec, 6), 'events_per_second': round(source / sec, 4), 'source_events': source,
                          'physical_inserts': physical, 'schedule_sha256': hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest(),
                          'overlap_reads': sum(r['completed_during_ingestion'] for r in finished)}

    def run_one(self, v, rep, pos, attempt):
        from methodology.tpcx_iot.stage91.experiment import expected_rows_from_watermark, make_probe
        lab = v['label']; h = self.comp[v['deployment_id']]; W = self.W
        seed = self.state['seeds'][lab]; ks = self.ks('run', lab, rep, attempt)
        pt = self.D.PhaseTimer(); key = f'r{rep}_{lab}_a{attempt}'
        self.state['runs'][key] = {'status': 'RUNNING', 'keyspace': ks, 'rep': rep, 'pos': pos, 'variant': lab, 'attempt': attempt, 'started_utc': now()}
        self.save()
        self.disk_gate(5 * 1024 ** 3, f'before run {key}')
        client = self.Client(['127.0.0.1'], 9042)
        ob_path = self.out / 'outboxes' / f'{key}.sqlite'
        try:
            pt('create'); self.M.create_keyspace(client, ks, h, self.ddl)
            pt('restore'); rest = self.SS.restore(self.KE.NAMES, seed['keyspace'], 'seed', ks, h['tables'])
            ident = all(rest[n]['sha256'] == seed['snapshot'][n]['sha256'] for n in self.KE.NAMES)
            if not ident:
                raise AssertionError(f'D6 restored state differs from the seed snapshot: {rest} vs {seed["snapshot"]}')
            ob_path.parent.mkdir(exist_ok=True); shutil.copyfile(self.out / seed['outbox'], ob_path)
            if self.D.sha256_file(ob_path) != seed['outbox_sha256']:
                raise AssertionError('seed outbox copy hash differs')
            pt('flush_gate'); gate = self.E.flush_gate(None, [ks])
            if not gate['passed']:
                raise AssertionError('flush gate failed ' + json.dumps(gate['violations'])[:300])
            client.session.set_keyspace(ks); client.prepared = {}
            plan = self.reads[h['route']['Q_READ_2_WINDOWS']['candidate_id']]
            pt('warmup'); warm = []
            for j in range(W['warmup_reads']):                                    # frozen warm-up probes, now deadline-bounded
                p = make_probe(W['seed_steps'] - 1, 10000 + j, sensors=W['sensors'], tick_ms=W['tick_ms'])
                r = self.D.timed_read_dl(client, plan, p, W, self.deadline)
                warm.append(r['status'])
                if r['status'] == 'incorrect':
                    raise AssertionError('P2 warmup oracle mismatch')
            ledger = self.D.BatchedOutbox(ob_path)
            st0 = {n: self.KE.K.nodetool(n, 'tablestats', ks, check=False) for n in self.KE.NAMES}
            pt('window'); self.measuring(True)
            try:
                with self.MG.MaintenanceGuard(self.KE.IPS, self.KE.NAMES, ks, 15.0, OTHER_CAMPAIGN_CONTAINERS) as guard:
                    raw, dyn = self.dynamic_phase(client, h, ledger, None)
            finally:
                self.measuring(False)
            pt('guard_report'); g = guard.report({n: self.KE.K.status_map(n) for n in self.KE.NAMES})
            ledger.close()
            pt('audit'); audit = self.D.audit_paginated(client, h, stations=W['stations'], sensors=W['sensors'],
                                                        total_steps=W['seed_steps'] + W['bench_steps'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
            pt('flush_tablestats'); self.E.flush(None, [ks]); st = self.E.tablestats(None, [ks])
            sstables = {n: self.KE.K.nodetool(n, 'tablestats', ks, check=False) for n in self.KE.NAMES}
            pt('hash'); final_hash = {n: self.SS.content_hash(n, ks) for n in self.KE.NAMES}
            pt('drop'); drop = self.SS.drop_run_keyspace(client.session, self.KE.NAMES, ks)
            pt('outbox'); ob_sha = self.D.sha256_file(ob_path)
            with open(ob_path, 'rb') as fi, gzip.open(str(ob_path) + '.gz', 'wb') as fo:
                shutil.copyfileobj(fi, fo)
            if self.D.sha256_file_gz_content(str(ob_path) + '.gz') != ob_sha:
                raise AssertionError('outbox compression not lossless')
            os.remove(ob_path)                                                    # compressed copy kept (content hash verified)
        finally:
            client.close()
        incorrect = [r for r in raw if r['status'] == 'incorrect']
        for r in raw:
            r.update(protocol_version=self.D.PROTOCOL_VERSION, machine_id=ES.MACHINE_ID, deviation_ids=self.D.DEVIATION_IDS, cohort_scope='NA', source_campaign='step12',
                     scale=self.scale, mode=self.mode, rep=rep, order_position=pos, variant=lab, attempt=attempt, window_passed=g['passed'])
        run = {'status': 'DONE', 'keyspace': ks, 'rep': rep, 'pos': pos, 'variant': lab, 'deployment_id': v['deployment_id'], 'attempt': attempt,
               'finished_utc': now(), 'restore_hash_identical': ident, 'restore': rest, 'flush_gate': gate['passed'], 'warmup_status': warm,
               **dyn, 'window_guard': {k: g[k] for k in ('passed', 'rule', 'checks', 'maintenance', 'per_node', 'window_seconds',
                                                       'other_keyspace_history', 'other_keyspace_tasks', 'sampling_errors')},
               'metrics': self.D.capped_metrics(raw, self.deadline * 1000), 'audit': audit,
               'storage_live_bytes': sum(x['space_used_live_bytes'] for x in st.values()),
               'storage_tables': {k[1]: x for k, x in st.items()}, 'final_sstable_hash': final_hash, 'drop': drop,
               'outbox_sha256': ob_sha, 'outbox_gz': str(Path(str(ob_path) + '.gz').relative_to(self.out)), 'phases': pt.done(),
               'tablestats_raw_before': {n: x[-3000:] for n, x in st0.items()}, 'tablestats_raw_after': {n: x[-3000:] for n, x in sstables.items()}}
        (self.out / 'guard_samples').mkdir(exist_ok=True)
        atomic(self.out / 'guard_samples' / f'{key}.json', g['samples'])
        self.state['runs'][key] = run; self.save()
        return raw, run, incorrect

    # ---------------------------------------------------------------------------------------------------- P3 (v7 Section 4)
    def p3_check(self):
        """After the first repetition: projected total = elapsed since campaign start + (reps-1) x wall time of repetition 1."""
        t0 = datetime.fromisoformat(self.state['created_utc']); r1 = datetime.fromisoformat(self.state['restarts'][0]['utc'])
        t1 = datetime.now(timezone.utc)
        rep1_h = (t1 - r1).total_seconds() / 3600; elapsed_h = (t1 - t0).total_seconds() / 3600
        proj = elapsed_h + (self.reps - 1) * rep1_h
        self.state['p3'] = {'utc': now(), 'rep1_hours': rep1_h, 'elapsed_hours': elapsed_h, 'projected_total_hours': proj,
                            'ceiling_hours': self.p3_hours, 'stop': proj > self.p3_hours}
        self.save(); self.status(phase='p3_check', **self.state['p3'])
        if proj > self.p3_hours:
            self.state['status'] = 'STOPPED_P3'; self.save()
            raise SystemExit(f'P3: projected {proj:.1f} h > {self.p3_hours} h')

    # ---------------------------------------------------------------------------------------------------- campaign
    def main(self):
        self.out.mkdir(parents=True, exist_ok=True)
        if self.state_path.exists() and any(r.get('status') == 'RUNNING' for r in self.state['runs'].values()):
            for k, r in self.state['runs'].items():
                if r.get('status') == 'RUNNING':
                    self.interrupt(f'run {k} interrupted', r); r['status'] = 'INTERRUPTED'
        self.save()
        self.state.setdefault('preflight', []).append({'utc': now(), 'healthy_s': self.KE.K.wait_healthy(),
                                                       'release': self.KE.K.nodetool(self.KE.NAMES[0], 'version').strip()})
        self.status(phase='preflight_ok', scale=self.scale, mode=self.mode)
        for v in self.variants:
            self.seed_variant(v)
        raw_path = self.out / 'RAW_RECORDS_tpcx_dl.csv'; disc = self.out / 'DISCARDED_RECORDS_tpcx_dl.csv'
        for rep in range(1, self.reps + 1):
            order = order_for(rep, self.labels)
            self.state.setdefault('orders', {})[str(rep)] = order
            if all(any(r.get('status') == 'DONE' and r.get('window_guard', {}).get('passed') and r['rep'] == rep and r['variant'] == l
                       for r in self.state['runs'].values()) for l in order):
                continue
            rest = self.E.restart(None, None)
            self.state.setdefault('restarts', []).append({'rep': rep, 'seconds': rest, 'utc': now()}); self.save()
            self.status(phase='rep_start', rep=rep, order=order, restart_s=rest)
            for pos, lab in enumerate(order, 1):
                if any(r.get('status') == 'DONE' and r.get('window_guard', {}).get('passed') and r['rep'] == rep and r['variant'] == lab
                       for r in self.state['runs'].values()):
                    continue
                v = next(x for x in self.variants if x['label'] == lab)
                done_attempts = [r['attempt'] for r in self.state['runs'].values() if r['rep'] == rep and r['variant'] == lab]
                for attempt in range(max(done_attempts, default=0) + 1, 4):
                    raw, run, incorrect = self.run_one(v, rep, pos, attempt)
                    target = raw_path if run['window_guard']['passed'] else disc
                    new = not target.exists()
                    with target.open('a', newline='') as f:
                        w = csv.DictWriter(f, fieldnames=RAW_COLS, extrasaction='ignore')
                        if new:
                            w.writeheader()
                        w.writerows(raw)
                    m = run['metrics']
                    self.status(phase='run_done', rep=rep, pos=pos, variant=lab, attempt=attempt, passed=run['window_guard']['passed'],
                                QCR=m['QCR_pct'], TR=m['TR_pct'], CML=m['CML_ms'], ev_s=run['events_per_second'],
                                compactions=run['window_guard']['maintenance']['compactions_measured_ks'],
                                flushes=run['window_guard']['maintenance']['flushes_measured_ks'], phases=run['phases'])
                    if incorrect:
                        self.state['status'] = 'STOPPED_P2_INCORRECT'; self.save()
                        raise SystemExit(f'P2: {len(incorrect)} incorrect answers in {lab} rep {rep}')
                    if run['window_guard']['passed']:
                        break
                    self.status(phase='attempt_discarded', rep=rep, variant=lab, attempt=attempt, checks=run['window_guard']['checks'])
                else:
                    self.state['status'] = 'FAILED_INFRASTRUCTURE'; self.save()
                    raise RuntimeError(f'window guard failed 3 times for {lab} rep {rep}')
            if rep == 1 and self.p3_hours and self.mode == 'campaign':
                self.p3_check()
        hashes = {r['schedule_sha256'] for r in self.state['runs'].values() if r.get('status') == 'DONE'}
        if len(hashes) != 1:
            raise AssertionError('query schedule differs between runs')
        self.state['schedule_sha256'] = hashes.pop()
        # D7 for the seed keyspaces at the end of the scale (after all repetitions used them)
        client = self.Client(['127.0.0.1'], 9042)
        try:
            for lab, s in self.state['seeds'].items():
                if s.get('status') == 'DONE' and not s.get('dropped'):
                    s['final_snapshot_hash'] = s['snapshot']
                    s['dropped'] = self.SS.drop_run_keyspace(client.session, self.KE.NAMES, s['keyspace'], own_tags=('seed',))
                    gz = self.out / (s['outbox'] + '.gz')
                    with open(self.out / s['outbox'], 'rb') as fi, gzip.open(gz, 'wb') as fo:
                        shutil.copyfileobj(fi, fo)
                    assert self.D.sha256_file_gz_content(gz) == s['outbox_sha256']
                    os.remove(self.out / s['outbox']); s['outbox_gz'] = str(gz.relative_to(self.out)); self.save()
        finally:
            client.close()
        self.state['status'] = 'COMPLETE'; self.state['finished_utc'] = now(); self.save()
        self.status(phase='complete', scale=self.scale, mode=self.mode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scale', required=True, choices=['S0', 'S1', 'S2', 'S3'])
    ap.add_argument('--mode', required=True, choices=['correctness', 'campaign'])
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--reps', type=int, default=5)
    ap.add_argument('--deadline', type=float, default=DEADLINE_S)
    ap.add_argument('--freeze', default=None)
    ap.add_argument('--p3-hours', type=float, default=None)
    a = ap.parse_args()
    out = a.out.resolve()
    assert ES.STEPDIR in out.parents, f'outputs must stay inside {ES.STEPDIR.name}'
    os.sched_setaffinity(0, {8, 9, 10, 11})
    c = Campaign(a.scale, a.mode, out, a.reps, a.deadline, a.freeze, a.p3_hours)
    try:
        c.main()
    except BaseException as exc:                                                  # noqa: BLE001
        c.state['last_error'] = repr(exc); c.state['traceback'] = traceback.format_exc(); c.save()
        c.measuring(False)
        raise


if __name__ == '__main__':
    main()
