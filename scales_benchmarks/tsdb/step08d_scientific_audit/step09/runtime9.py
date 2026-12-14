"""Step 9 planning - runtime decomposition of TPCx S0/S1/S2 and TSBS S0/S1 from existing evidence only (no execution).

    python runtime9.py -> STEP09_RUNTIME_DECOMPOSITION.csv
Evidence classes:
  MEASURED         timed by the harness or logged (RUN7 start/finish, seed_load_seconds, ingest_seconds, load_seconds,
                   RESTARTS.jsonl, TSBS window_seconds, raw latencies, generation_chain.log, CLEANUP_LOG.json)
  DERIVED_RESIDUAL wall time minus the measured sequential components (contains several untimed phases, listed)
  ESTIMATE         model-based split of a measured interval (stated formula)
  NOT_RECORDED     component exists but was never timed separately (its time is inside another row)
  CONCURRENT       runs in parallel and adds no wall time
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = HERE.parents[1]
S7 = TS / 'step07_performance'
DATA = TS.parents[1] / 'scales_benchmarks_data'
rows = []


def add(scn, run, comp, sec, ev, src, note=''):
    rows.append({'scenario': scn, 'run': run, 'component': comp, 'seconds': None if sec is None else round(sec, 1),
                 'hours': None if sec is None else round(sec / 3600, 3), 'evidence': ev, 'source': src, 'note': note})


def wall(p):
    r = json.loads(p.read_text())
    f = r.get('finished_utc', '')
    if not f or not f[0].isdigit():
        return r, None
    return r, (datetime.fromisoformat(f) - datetime.fromisoformat(r['started_utc'])).total_seconds()


def restarts(d, run='run1'):
    p = d / f'{run}_adapter_logs/RESTARTS.jsonl'
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


GEN = {m.group(1): float(m.group(2)) for m in re.finditer(r'(\w+_S\d) GENERATED \d+ ([\d.]+) s', (DATA / 'generation_chain.log').read_text())}


def tpcx(scale):
    scn = f'tpcx_{scale}'
    add(scn, 'dataset', 'dataset_generation', GEN.get(f'tpcx_{scale}'), 'MEASURED' if f'tpcx_{scale}' in GEN else 'NOT_RECORDED',
        'scales_benchmarks_data/generation_chain.log', 'Step 3 file; the TPCx harness regenerates events in memory (frozen generator) during the run')
    for kind, d in (('correctness', S7 / f'correctness/tpcx_{scale}'), ('benchmark', S7 / f'benchmark/tpcx/{scale}')):
        for rp in sorted(d.glob('run*_RUN7.json')):
            run = rp.name.split('_')[0]; r, w = wall(rp)
            label = f'{kind}/{run} ({r["status"]})'
            mp = d / run / 'manifest.json'
            if not mp.exists():
                mp = d / run / 'manifest_partial.json'
            if not mp.exists():
                add(scn, label, 'wall_total', w, 'MEASURED' if w else 'NOT_RECORDED', str(rp.relative_to(TS)), 'interrupted (power outage); no manifest' if not w else '')
                continue
            m = json.loads(mp.read_text()); runs = m.get('runs', [])
            fail = d / run / 'failure_manifest.json'
            disc = json.loads((S7 / 'manifests/TPCX_S2_FINDING.json').read_text())['windows_before_failure'] if (kind == 'benchmark' and scale == 'S2') else []
            seed = sum(x['seed_load_seconds'] for x in runs); ing = sum(x['ingest_seconds'] for x in runs)
            extra_ing = sum(x['window_s'] for x in disc if not x['guard'])            # discarded attempts (logged in the finding)
            rs = restarts(d, run); rst = sum(x['total_s'] for x in rs)
            reads = [x for x in csv.DictReader((d / run / 'raw_reads.csv').open())] if (d / run / 'raw_reads.csv').exists() else []
            rd = sum(float(x['latency_ms']) for x in reads) / 1e3
            add(scn, label, 'wall_total', w, 'MEASURED', str(rp.relative_to(TS)), f'{len(runs)} accepted windows')
            add(scn, label, 'materialization_seed_load', seed, 'MEASURED', 'manifest runs[].seed_load_seconds', 'synchronous inserts into every table + SQLite outbox commit per event')
            add(scn, label, 'ingestion_measured_window', ing, 'MEASURED', 'manifest runs[].ingest_seconds', 'synchronous dynamic ingestion with 2 concurrent reader threads')
            if extra_ing:
                add(scn, label, 'ingestion_discarded_attempts', extra_ing, 'MEASURED', 'manifests/TPCX_S2_FINDING.json window_s', 'isolation guard failed (self-induced compaction)')
            add(scn, label, 'measured_query_execution', rd, 'MEASURED', 'raw_reads.csv latency sum', 'CONCURRENT with ingestion (overlaps the ingestion window; not additive)')
            add(scn, label, 'restart_drain_stop_healthy', rst, 'MEASURED', f'{run}_adapter_logs/RESTARTS.jsonl',
                f'{len(rs)} cold restarts; drain {sum(x["drain_s"] for x in rs):.0f} s (flush of memtables), stop {sum(x["stop_s"] for x in rs):.0f} s, healthy wait {sum(x["healthy_wait_s"] for x in rs):.0f} s')
            add(scn, label, 'warmup', None, 'NOT_RECORDED', 'workload.warmup_reads=10', 'inside the residual; 10 untimed reads per window')
            add(scn, label, 'oracle_and_correctness_checks', None, 'NOT_RECORDED', 'measure.run_variant', 'seed verify (strict count), probe/oracle comparison outside the timer, count_all + full audit of all records: inside the residual')
            add(scn, label, 'outbox_operations', None, 'NOT_RECORDED', 'outboxes/*.sqlite',
                f'per-event SQLite commits are inside seed/ingestion; outbox disk measured: see outbox_disk_bytes row')
            add(scn, label, 'flush_and_compaction', None, 'NOT_RECORDED', 'E.flush, flush_gate, tablestats', 'two flushes + gate + tablestats per window: inside the residual (drain at restart is measured above)')
            res = w - seed - ing - extra_ing - rst if w else None
            add(scn, label, 'residual_untimed', res, 'DERIVED_RESIDUAL', 'wall - seed - ingestion - restarts',
                'keyspace creation, seed verification, warm-up, flushes and gates, count + full audit, tablestats, outbox close, bookkeeping')
            add(scn, label, 'infrastructure_monitoring', 0.0, 'CONCURRENT', f'{run}_monitor.csv', 'sampling sidecar on CPUs 22-23; no added wall time')
            ob = d / run / 'outboxes'
            if ob.exists():
                add(scn, label, 'outbox_disk_bytes', sum(p.stat().st_size for p in ob.rglob('*') if p.is_file()), 'MEASURED', str(ob.relative_to(TS)),
                    'bytes (not seconds): SQLite ledgers kept for audit')


def tsbs(scale):
    scn = f'tsbs_{scale}'
    add(scn, 'dataset', 'dataset_generation', GEN.get(f'tsbs_{scale}'), 'MEASURED' if f'tsbs_{scale}' in GEN else 'NOT_RECORDED',
        'scales_benchmarks_data/generation_chain.log', 'S0 generated in Step 3 before the chain log')
    for kind, d in (('correctness', S7 / f'correctness/tsbs_{scale}'), ('benchmark', S7 / f'benchmark/tsbs/{scale}-N')):
        for rp in sorted(d.glob('run*_RUN7.json')):
            run = rp.name.split('_')[0]; r, w = wall(rp); label = f'{kind}/{run} ({r["status"]})'
            add(scn, label, 'wall_total', w, 'MEASURED', str(rp.relative_to(TS)))
            if r['status'] != 'COMPLETE':
                continue
            load = list(csv.DictReader((d / run / 'load.csv').open())); ld = sum(float(x['load_seconds']) for x in load)
            m = json.loads((d / run / 'manifest.json').read_text()); reps = m.get('repetitions', [])
            win = sum(x['window_seconds'] for x in reps); rst = sum(x['restart_seconds'] for x in reps)
            raw = d / run / 'raw_latencies.csv'
            lat = sum(float(x['latency_ms']) for x in csv.DictReader(raw.open())) / 1e3 if raw.exists() else 0.0
            warm, rounds = m['warmup'], m['rounds']
            add(scn, label, 'materialization_load', ld, 'MEASURED', 'load.csv load_seconds', f'{len(load)} deployments loaded sequentially')
            add(scn, label, 'restart_drain_stop_healthy', rst, 'MEASURED', 'manifest repetitions[].restart_seconds', f'{len(reps)} cold restarts')
            add(scn, label, 'measured_query_execution', lat, 'MEASURED', 'raw_latencies.csv latency sum', f'{reps and reps[0]["raw_rows"]} timed executions per rep')
            wu = lat * warm / rounds
            add(scn, label, 'warmup', wu, 'ESTIMATE', 'measured latency x warmup/rounds', f'{warm} untimed rounds inside the window')
            add(scn, label, 'client_overhead_in_window', win - lat - wu, 'DERIVED_RESIDUAL', 'window_seconds - measured - warm-up estimate',
                'Python result comparison with the oracle per execution, shuffling, bookkeeping')
            pre = lat * 3 / rounds                                      # 96 instances = 3 per class = 3 round-equivalents per rep
            add(scn, label, 'oracle_precheck_all_routes', pre, 'ESTIMATE', 'measured latency x 3/rounds', 'every instance on every route before each window (96 x 26 executions)')
            res = w - ld - win - rst - pre
            add(scn, label, 'residual_untimed', res, 'DERIVED_RESIDUAL', 'wall - load - windows - restarts - precheck estimate',
                'dataset parse, oracle precomputation (Oracle(events) + 96 answers), keyspace/DDL, initial flush + compaction wait, flush gates, tablestats, storage measurement')
            add(scn, label, 'flush_and_compaction', None, 'NOT_RECORDED', 'E.flush / E.wait_compactions / flush_gate', 'inside the residual')
            add(scn, label, 'ingestion', None, 'NOT_RECORDED', 'n/a', 'TSBS has no dynamic ingestion phase')
            add(scn, label, 'infrastructure_monitoring', 0.0, 'CONCURRENT', f'{run}_monitor.csv', 'sampling sidecar; no added wall time')


def main():
    for s in ('S0', 'S1', 'S2'):
        tpcx(s)
    for s in ('S0', 'S1'):
        tsbs(s)
    c = json.loads((S7 / 'manifests/CLEANUP_LOG.json').read_text())
    add('all', 'step07 cleanup (Step 6 keyspaces)', 'cleanup', c['seconds'], 'MEASURED', 'step07 manifests/CLEANUP_LOG.json', f"{c['dropped']} keyspaces dropped")
    keys = list(rows[0])
    with (HERE / 'STEP09_RUNTIME_DECOMPOSITION.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    for r in rows:
        if r['component'] in ('wall_total', 'materialization_seed_load', 'materialization_load', 'ingestion_measured_window', 'ingestion_discarded_attempts',
                              'measured_query_execution', 'restart_drain_stop_healthy', 'residual_untimed', 'warmup', 'oracle_precheck_all_routes', 'client_overhead_in_window', 'outbox_disk_bytes'):
            print(r['scenario'], r['run'][:28].ljust(28), r['component'].ljust(30), r['hours'] if r['component'] != 'outbox_disk_bytes' else f"{r['seconds'] / 1e9:.2f} GB", r['evidence'])


if __name__ == '__main__':
    main()
