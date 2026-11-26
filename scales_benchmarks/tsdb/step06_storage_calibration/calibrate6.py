"""Step 6 storage calibration of one (benchmark, scale): one deployment at a time, reference first.

    python calibrate6.py --benchmark iot|tpcx|tsbs --scale S0|S1|S2|S3 [--deployment LABEL]

Per deployment:
  gates  : previous scale of the same benchmark fully PASSed (S0 needs the Step 5 evidence); monitor abort flag absent;
           cluster healthy; disk gate with the projected INCREMENTAL peak (projected aggregate x (1 + compaction headroom)
           + cluster commitlog peak + outputs); free/reserve logged.
  load   : loader6 (frozen materializers on bounded units) with monitor6 running; TPCx: seed (130 steps) -> stable gate
           -> measurement 'after_seed' -> dynamic (500 steps) -> stable gate -> measurement 'after_ingestion'.
  measure: per node and per table: tablestats, tablehistograms, compactionhistory, compactionstats, allocated and
           apparent bytes (snapshots/backups excluded and reported separately), commitlog bytes, compression parameters.
  validate: validate6 (exhaustive read-back for the declared scales + sampled independent oracle).
Outputs: calibration/<bench>/<scale>/<label>/RESULT.json (+ raw/). Completed deployments are skipped (resumable); a
partial attempt is kept and the next attempt uses a NEW keyspace suffix (_a2, ...): nothing is dropped.
Statuses: PASS | SKIPPED_CAPACITY | BLOCKED_MEMORY | BLOCKED_RUNTIME | BLOCKED_CORRECTNESS.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

STEP6 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP6))
import common6 as C  # noqa: E402
import loader6 as LD  # noqa: E402
import validate6 as V  # noqa: E402

ABORT = STEP6 / 'manifests/ABORT.flag'
ORDER = ['S0', 'S1', 'S2', 'S3']


def short(bench, label):
    if label in ('BASELINE_ORIGINAL',):
        return 'ref'
    if label in ('b_tpcx_logical_raw', 'B_tsbs_series_bigint'):
        return 'base'
    return label.lower()


def keyspace_for(bench, scale, label, attempt):
    ks = f'sl_s6_{bench}_{scale.lower()}_{short(bench, label)}' + (f'_a{attempt}' if attempt > 1 else '')
    assert len(ks) <= 48 and ks.replace('_', '').isalnum()
    return ks


def ordered_variants(bench):
    B = LD.Bench(bench); ref = C.CFG['references'][bench].split()[0]
    vs = sorted(B.variants, key=lambda v: (v['label'] != ref,))
    return B, vs


def logical(bench, scale):
    s = C.CFG['scales'][bench][scale]
    if bench == 'iot':
        return {'entities': s['devices'], 'entity': 'device', 'logical_units': s['metric_cells'], 'unit': 'metric cell', 'records': s['metric_cells']}
    if bench == 'tpcx':
        return {'entities': s['stations'], 'entity': 'station', 'logical_units': s['events'], 'unit': 'event', 'records': s['events']}
    return {'entities': s['hosts'], 'entity': 'host', 'logical_units': s['metric_cells'], 'unit': 'metric cell', 'records': s['metric_cells'] // 10}


def predicted_bytes(bench, scale, label):
    """Projected aggregate allocated bytes of THIS deployment at THIS scale (planning only, for the disk gate)."""
    k = C.CFG['scale_factor_vs_S0'][bench]
    for prev in reversed(ORDER[:ORDER.index(scale)]):
        p = STEP6 / f'calibration/{bench}/{prev}/{label}/RESULT.json'
        if p.exists() and C.read(p)['status'] == 'PASS':
            m = C.read(p)['measurements'][-1]['aggregate_allocated_bytes']
            return int(m * k[scale] / k[prev]), f'measured {prev} x {k[scale] / k[prev]:g}'
    agg = {(r['benchmark'], r['deployment']): r for r in csv.DictReader((C.STEP5 / 'analysis/STORAGE_AGGREGATE.csv').open())}
    r = agg.get((bench, label)) or agg.get((bench, 'BASELINE_ORIGINAL'))
    return int(float(r['rf3_aggregate_physical_bytes']) * k[scale]), f'Step 5 measured S0 RF3 x {k[scale]}'


def prerequisite(bench, scale):
    if scale == 'S0':
        v = C.read(C.STEP5 / 'cluster/CLUSTER_VALIDATION.json'); r = C.read(C.STEP5 / 'cluster/REPLICATION_VALIDATION.json')
        if v['status'] != 'PASS' or r['status'] != 'PASS':
            raise SystemExit('GATE: Step 5 cluster/replication evidence not PASS')
        return
    prev = ORDER[ORDER.index(scale) - 1]
    s = STEP6 / f'calibration/{bench}/{prev}/SCALE_STATUS.json'
    if not s.exists() or C.read(s)['status'] != 'PASS':
        raise SystemExit(f'GATE: {bench} {prev} not fully PASSed; {scale} cannot start (no silent bypass)')


def measure(keyspace, raw_dir, phase):
    raw_dir.mkdir(parents=True, exist_ok=True)
    per_node = {}
    for n in C.NODES:
        ts_txt = C.nodetool(n, 'tablestats', keyspace); (raw_dir / f'{phase}_{n}_tablestats.txt').write_text(ts_txt)
        ts = C.parse_tablestats(ts_txt)
        hist = {}
        for t in ts:
            h = C.nodetool(n, 'tablehistograms', keyspace, t, check=False); (raw_dir / f'{phase}_{n}_{t}_histograms.txt').write_text(h)
            hist[t] = C.parse_histograms(h)
        ch = C.nodetool(n, 'compactionhistory', check=False)
        (raw_dir / f'{phase}_{n}_compactionhistory.txt').write_text('\n'.join(l for l in ch.splitlines()[:2] + [l for l in ch.splitlines() if keyspace in l]))
        cs = C.nodetool(n, 'compactionstats', check=False); (raw_dir / f'{phase}_{n}_compactionstats.txt').write_text(cs)
        st = C.node_storage(n, keyspace)
        per_node[n] = {'tablestats': ts, 'histograms': hist, 'storage': st, 'measured_utc': C.now(),
                       'compaction_history_rows_for_keyspace': sum(1 for l in ch.splitlines() if keyspace in l)}
    cl, s = LD._connect(raw_dir, keyspace)
    comp = {r.table_name: dict(r.compression) for r in s.execute('SELECT table_name, compression FROM system_schema.tables WHERE keyspace_name=%s', (keyspace,))}
    cl.shutdown()
    return {'phase': phase, 'per_node': per_node, 'compression_params': comp,
            'aggregate_allocated_bytes': sum(v['storage']['keyspace_allocated_bytes'] for v in per_node.values()),
            'aggregate_apparent_bytes': sum(v['storage']['keyspace_apparent_bytes'] for v in per_node.values()),
            'aggregate_snapshot_allocated_bytes': sum(v['storage']['keyspace_snapshot_allocated_bytes'] for v in per_node.values()),
            'aggregate_live_sstable_bytes': sum(sum(t.get('space_used_live_bytes', 0) for t in v['tablestats'].values()) for v in per_node.values()),
            'aggregate_total_sstable_bytes': sum(sum(t.get('space_used_total_bytes', 0) for t in v['tablestats'].values()) for v in per_node.values()),
            'commitlog_allocated_bytes': sum(v['storage']['commitlog_allocated_bytes'] for v in per_node.values())}


class Monitor:
    def __init__(self, out):
        self.csv = out; self.p = subprocess.Popen([sys.executable, str(STEP6 / 'monitor6.py'), str(out), str(ABORT)],
                                                  stdout=subprocess.DEVNULL, stderr=open(str(out) + '.err', 'w'))

    def stop(self):
        Path(str(self.csv) + '.stop').touch(); self.p.wait(timeout=180)
        return C.read(str(self.csv) + '.summary.json')


def run_deployment(bench, scale, v, B):
    label = v['label']; d = STEP6 / f'calibration/{bench}/{scale}/{label}'
    if (d / 'RESULT.json').exists() and C.read(d / 'RESULT.json')['status'] == 'PASS':
        print('skip (already PASS)', bench, scale, label, flush=True); return C.read(d / 'RESULT.json')
    attempts = sorted(d.glob('run_*')) if d.exists() else []
    attempt = len(attempts) + 1; run_id = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + f'_{os.getpid()}'
    rd = d / f'run_{run_id}'; rd.mkdir(parents=True, exist_ok=False)
    ks = keyspace_for(bench, scale, label, attempt)
    C.append_jsonl(STEP6 / 'manifests/OWNED_KEYSPACES.jsonl', {'utc': C.now(), 'keyspace': ks, 'benchmark': bench, 'scale': scale,
                                                                 'deployment': label, 'run_id': run_id, 'owner': 'STEP6'})
    res = {'benchmark': bench, 'scale': scale, 'deployment': label, 'v3_deployment_id': v.get('v3_deployment_id'), 'kind': v['kind'],
           'keyspace': ks, 'run_id': run_id, 'attempt': attempt, 'logical': logical(bench, scale), 'started_utc': C.now(), 'measurements': [],
           'validation': {}, 'loads': {}}
    mon = None
    try:
        C.check_abort_flag(ABORT)
        C.K.wait_healthy(timeout=300)
        pred, basis = predicted_bytes(bench, scale, label)
        G = C.CFG['projection_for_gate']
        need = int(pred * (1 + G['compaction_headroom']) + G['commitlog_peak_bytes_cluster'] + pred * G['outputs_fraction'])
        res['projection'] = {'predicted_aggregate_bytes': pred, 'basis': basis, 'gate_needed_bytes': need}
        res['disk_before'] = C.disk_gate(need, STEP6 / 'preflight/DISK_GATE_LOG.jsonl', f'before load {ks}')
        mon = Monitor(rd / 'monitor.csv')
        phases = ['seed', 'dynamic'] if bench == 'tpcx' else [None]
        for i, ph in enumerate(phases):
            t0 = time.time()
            ld = LD.load_deployment(bench, v, scale, ks, rd / 'driver_logs', phase=ph, create=(i == 0), flag=str(ABORT))
            res['loads'][ph or 'load'] = ld
            C.check_abort_flag(ABORT)
            gate = C.stable_gate(ks, rd); res['loads'][ph or 'load']['stable_gate'] = gate
            name = {'seed': 'after_seed', 'dynamic': 'after_ingestion', None: 'after_load'}[ph]
            m = measure(ks, rd / 'raw', name); m['load_elapsed_seconds'] = round(time.time() - t0, 1); res['measurements'].append(m)
            if bench == 'tpcx' and ph == 'seed':                  # cumulative expectation for the final read-back
                res['validation']['after_seed'] = V.validate(bench, v, scale, ks, ld, rd / 'driver_logs', phase='seed', exhaustive_scan=False)
        last = res['loads']['dynamic'] if bench == 'tpcx' else res['loads']['load']
        if bench == 'tpcx':                                       # final expectation = seed + dynamic writes/digests per table
            seed = res['loads']['seed']; last = {**last, 'writes_per_table': {t: seed['writes_per_table'].get(t, 0) + last['writes_per_table'].get(t, 0)
                                                                            for t in set(seed['writes_per_table']) | set(last['writes_per_table'])},
                                                 'digest_per_table': {t: format((int(seed['digest_per_table'].get(t, '0'), 16) + int(last['digest_per_table'].get(t, '0'), 16)) % LD.MOD, 'x')
                                                                      for t in set(seed['digest_per_table']) | set(last['digest_per_table'])},
                                                 'columns_per_table': {**seed['columns_per_table'], **last['columns_per_table']}}
        exh = scale in C.CFG['validation']['exhaustive_scales'] or os.environ.get('S6_EXHAUSTIVE_S3') == '1'
        res['validation']['final'] = V.validate(bench, v, scale, ks, last, rd / 'driver_logs', phase='dynamic' if bench == 'tpcx' else None,
                                                exhaustive_scan=exh)
        res['monitor'] = mon.stop(); mon = None
        ok = all(x['status'] == 'PASS' for x in res['validation'].values())
        res['status'] = 'PASS' if ok else 'BLOCKED_CORRECTNESS'
    except C.CapacityAbort as exc:
        res['status'] = 'SKIPPED_CAPACITY'; res['error'] = str(exc)
    except C.SafetyAbort as exc:
        txt = str(exc); res['status'] = 'BLOCKED_MEMORY' if ('heap' in txt or 'memory' in txt or 'OOM' in txt or 'MemAvailable' in txt) else 'SKIPPED_CAPACITY'
        res['error'] = txt
    except TimeoutError as exc:
        res['status'] = 'BLOCKED_RUNTIME'; res['error'] = repr(exc)
    except Exception as exc:                                          # noqa: BLE001
        txt = repr(exc)
        if 'monitor abort' in txt:                                    # SafetyAbort raised inside a loader worker
            res['status'] = 'BLOCKED_MEMORY' if any(k in txt for k in ('memory', 'heap', 'OOM', 'oom', 'MemAvailable')) else 'SKIPPED_CAPACITY'
        else:
            res['status'] = 'BLOCKED_RUNTIME'
        res['error'] = repr(exc); res['traceback'] = traceback.format_exc()
    finally:
        if mon is not None:
            try:
                res['monitor'] = mon.stop()
            except Exception:                                         # noqa: BLE001
                pass
        res['finished_utc'] = C.now(); res['disk_after'] = C.disk_state()
        C.dump(rd / 'RUN.json', res)
        if res['status'] == 'PASS':
            C.dump(d / 'RESULT.json', res)
    print('DEPLOYMENT', bench, scale, label, res['status'], {m['phase']: m['aggregate_allocated_bytes'] for m in res['measurements']},
          res.get('error', '')[:300], flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--benchmark', required=True, choices=['iot', 'tpcx', 'tsbs'])
    ap.add_argument('--scale', required=True, choices=ORDER)
    ap.add_argument('--deployment')
    a = ap.parse_args()
    os.sched_setaffinity(0, set(range(16, 22)))
    fz = STEP6 / 'manifests/CALIBRATION_FREEZE.json'
    if not fz.exists():
        raise SystemExit('GATE: run ./run_step06.sh freeze first')
    sys.path.insert(0, str(STEP6 / 'manifests')); import freeze6  # noqa: E402
    if C.read(fz)['code_sha256'] != freeze6.code_hashes():
        raise SystemExit('GATE: Step 6 code changed after the calibration freeze')
    prerequisite(a.benchmark, a.scale)
    B, vs = ordered_variants(a.benchmark)
    if a.deployment:
        vs = [v for v in vs if v['label'] == a.deployment]
    results = []
    for v in vs:
        r = run_deployment(a.benchmark, a.scale, v, B); results.append(r)
        if r['status'] != 'PASS':
            break                                                     # never continue silently after a failure
    allv = ordered_variants(a.benchmark)[1]
    done = {v['label']: (STEP6 / f'calibration/{a.benchmark}/{a.scale}/{v["label"]}/RESULT.json').exists() for v in allv}
    st = 'PASS' if all(done.values()) else (results[-1]['status'] if results and results[-1]['status'] != 'PASS' else 'INCOMPLETE')
    C.dump(STEP6 / f'calibration/{a.benchmark}/{a.scale}/SCALE_STATUS.json', {'utc': C.now(), 'status': st, 'deployments': done})
    print('SCALE', a.benchmark, a.scale, st, flush=True)
    if st != 'PASS':
        sys.exit(4)                                                   # chains must stop on a failed scale


if __name__ == '__main__':
    main()
