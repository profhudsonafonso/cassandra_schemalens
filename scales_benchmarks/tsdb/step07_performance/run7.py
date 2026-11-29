"""Step 7 runner: frozen Step 4/5 harnesses on the RF3 cluster (swap-remediated), one (benchmark, scale, mode) per call.

    python run7.py --benchmark iot|tpcx|tsbs --scale S0|S1|S2|S3 --mode correctness|benchmark --out DIR

Unchanged: the harness measurement loops (repetitions, warm-ups, rounds, seeds, counterbalanced orders, cold restart,
flush gate, isolation guard, oracle check of every timed response, raw output format) and the Step 5 cluster adapter
(cluster_env: 3 contact points, TokenAware(DCAware dc1), LOCAL_QUORUM, NTS dc1:3 keyspaces, per-node gates).
In-memory patches (declared in manifests/PROTOCOL_FREEZE.json):
  * IoT/TSBS loading: Step 6 bounded-memory loader (frozen materializers; LOADER_EQUIVALENCE 78/78) with the frozen
    LOADING policy (10 processes, CPUs 8-11 + 16-21), then EXHAUSTIVE content validation (row count + multiset digest)
    of every keyspace before any measurement. Measured client concurrency is the Step 5 one (single client, CPUs 8-11).
  * scale: IoT data of the scale (queries/oracle on d_0..d_8, nested-identical to S0); TSBS S{k}-N file + host inventory
    (full-roster instances re-bound; in-memory independent Oracle); TPCx WORKLOAD['stations'] of the scale.
  * fresh run tags / keyspace prefixes per (benchmark, scale, mode) so nothing from Steps 4-6 is reused or overwritten.
  * isolation guard extended with the predeclared infrastructure checks (swap.current = 0, no OOM event, no JVM pause
    > 5 s in the window from Cassandra GCInspector, 3 nodes UN): a failing window is discarded and repeated (harness
    policy, max 3 attempts) - never silently.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

STEP7 = Path(__file__).resolve().parent
REPO = STEP7.parents[2]
S4 = REPO / 'scales_benchmarks/tsdb/step04_single_node'
S5 = REPO / 'scales_benchmarks/tsdb/step05_cluster'
S6 = REPO / 'scales_benchmarks/tsdb/step06_storage_calibration'
for p in (STEP7, S6, S5, S4, S4 / 'benchmark', REPO / 'methodology/protocolo_v1'):
    sys.path.insert(0, str(p))
import cluster_env as KE  # noqa: E402  (Step 5 adapter, unchanged)
import common_s4 as C4  # noqa: E402
import cassandra_env as E  # noqa: E402
import loader6 as LD  # noqa: E402
import validate6 as V6  # noqa: E402

ABORT = STEP7 / 'manifests/ABORT.flag'
CLUSTER_NAME = 'sl_scales_tsdb_rf3_cluster'
NODES = KE.NAMES
FZ = STEP7 / 'manifests/PROTOCOL_FREEZE.json'
STATIONS = {'S0': 2, 'S1': 20, 'S2': 200, 'S3': 500}
HOSTS = {'S0': 40, 'S1': 400, 'S2': 4000, 'S3': 40000}


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_dump(p, obj):
    tmp = Path(str(p) + '.tmp'); tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + '\n'); os.replace(tmp, p)


class _NoStop:
    """Harness `finally: docker stop` must never stop campaign nodes."""
    def __getattr__(self, k):
        return getattr(subprocess, k)

    def run(self, cmd, *a, **k):
        if isinstance(cmd, list) and cmd[:2] == ['docker', 'stop']:
            return subprocess.CompletedProcess(cmd, 0, '', '')
        return subprocess.run(cmd, *a, **k)


# ------------------------------------------------------------------------------------------------ infrastructure checks
def cgroup(node):
    cid = subprocess.run(['docker', 'inspect', '-f', '{{.Id}}', node], capture_output=True, text=True).stdout.strip()
    p = Path(f'/sys/fs/cgroup/system.slice/docker-{cid}.scope')
    ev = {l.split()[0]: int(l.split()[1]) for l in (p / 'memory.events').read_text().splitlines()}
    return {'swap': int((p / 'memory.swap.current').read_text()), 'oom': ev.get('oom', 0) + ev.get('oom_kill', 0)}


def gc_pauses_since(node, t0):
    """JVM pauses > 5 s logged by Cassandra (GCInspector / local pause) after UTC epoch t0."""
    out = subprocess.run(['docker', 'exec', node, 'sh', '-c', "grep -E 'GCInspector|local pause' /var/log/cassandra/system.log | tail -200"],
                         capture_output=True, text=True).stdout
    bad = []
    for l in out.splitlines():
        m = re.search(r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),(\d{3})', l)
        if not m:
            continue
        ts = datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp()
        ms = re.search(r'GC in (\d+)ms', l); ns = re.search(r'local pause of (\d+)ns', l)
        pause = int(ms.group(1)) if ms else (int(ns.group(1)) / 1e6 if ns else 0)
        if ts >= t0 and pause > 5000:
            bad.append({'utc': m.group(1), 'pause_ms': pause})
    return bad


def extend_guard():
    Base = E.IsolationGuard

    class Guard7(Base):
        def __enter__(self):
            self._t0 = time.time(); self._c0 = {n: cgroup(n) for n in NODES}
            return super().__enter__()

        def report(self):
            r = super().report()
            c1 = {n: cgroup(n) for n in NODES}
            views = {n: KE.K.status_map(n) for n in NODES}
            infra = {'swap_zero': all(c1[n]['swap'] == 0 for n in NODES),
                     'no_oom_event': all(c1[n]['oom'] == self._c0[n]['oom'] for n in NODES),
                     'jvm_pauses_over_5s': {n: gc_pauses_since(n, self._t0) for n in NODES},
                     'all_UN': all(set(v.values()) == {'UN'} and len(v) == 3 for v in views.values())}
            infra['no_long_pause'] = not any(infra['jvm_pauses_over_5s'].values())
            infra['passed'] = infra['swap_zero'] and infra['no_oom_event'] and infra['no_long_pause'] and infra['all_UN']
            r['infrastructure'] = infra; r['compaction_guard_passed'] = r['passed']
            r['passed'] = r['passed'] and infra['passed']
            return r
    E.IsolationGuard = Guard7


# ------------------------------------------------------------------------------------------------ loading through the Step 6 loader
def loading_policy(fz):
    pol = fz['loading_policy']
    LD.workers_for = lambda scale: {'workers': pol['workers'], 'worker_cpus': pol['worker_cpus']}


def load_and_validate(bench, v, scale, ks, log_dir, report):
    t0 = time.time()
    ld = LD.load_deployment(bench, v, scale, ks, log_dir, flag=str(ABORT))
    flush_ok = True
    for n in NODES:
        KE.K.nodetool(n, 'flush', ks)
    ex = V6.exhaustive(ks, ld, log_dir, scale)
    rec = {'keyspace': ks, 'label': v['label'], 'load_seconds': ld['seconds'], 'writes': sum(ld['writes_per_table'].values()),
           'retries': ld['retries'], 'exhaustive_validation': {t: {k: x[k] for k in ('rows_read', 'rows_written', 'count_equal', 'digest_equal')}
                                                              for t, x in ex['per_table'].items()},
           'validation_status': ex['status'], 'seconds_total': round(time.time() - t0, 1)}
    report.append(rec)
    if ex['status'] != 'PASS' or not flush_ok:
        raise AssertionError(f'content validation failed for {ks}: {json.dumps(rec)[:400]}')
    return ld


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--benchmark', required=True, choices=['iot', 'tpcx', 'tsbs'])
    ap.add_argument('--scale', required=True, choices=['S0', 'S1', 'S2', 'S3'])
    ap.add_argument('--mode', required=True, choices=['correctness', 'benchmark'])
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--attempt', type=int, default=1)     # retry of a failed run: fresh keyspaces (failed ones are kept)
    a = ap.parse_args(); out = a.out.resolve(); b, s, mode = a.benchmark, a.scale, a.mode
    fz = json.loads(FZ.read_text())
    if out.exists():
        raise SystemExit(f'{out} exists; completed runs are never overwritten')
    out.parent.mkdir(parents=True, exist_ok=True)
    run = {'benchmark': b, 'scale': s, 'mode': mode, 'out': str(out), 'run_id': time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + f'_{os.getpid()}',
           'started_utc': now(), 'status': 'RUNNING', 'loads': []}
    manifest = out.parent / f'{out.name}_RUN7.json'; atomic_dump(manifest, run)
    logs = out.parent / f'{out.name}_adapter_logs'
    KE.patch_driver(logs); KE.apply(E, C4, ABORT); extend_guard(); loading_policy(fz)
    KE.patch_driver = lambda *a, **k: None       # idempotent: loader6._connect re-patches on every call (nested wrappers -> RecursionError)
    tags = fz['run_tags'][b][s][mode]
    if a.attempt > 1:
        tags = tags[:5] + str(a.attempt)                    # digits never collide with the first-attempt tags (end in a/b)
    run['attempt'] = a.attempt; run['run_tag'] = tags
    orig_read = C4.read

    def read(p):
        d = orig_read(p)
        if str(p).endswith('step04_single_node/manifests/PROTOCOL_FREEZE.json'):
            d = json.loads(json.dumps(d))
            if b == 'tsbs':
                d['tsbs_nested']['run_tag'] = tags
                if mode == 'correctness':
                    d['tsbs_nested']['warmup'] = 0; d['tsbs_nested']['rounds'] = 1
            if b == 'tpcx':
                d['tpcx']['run_tag'] = tags
        if str(p).endswith('recovery/TSBS_MASTER_MANIFEST.json') and b == 'tsbs':
            d = json.loads(json.dumps(d)); d['subsets']['S0-N'] = d['subsets'][f'{s}-N']   # harness reads the 'S0-N' slot
        return d
    C4.read = read
    mon = subprocess.Popen([sys.executable, str(STEP7 / 'monitor7.py'), str(out.parent / f'{out.name}_monitor.csv'), str(ABORT)],
                           stdout=subprocess.DEVNULL, stderr=open(str(out.parent / f'{out.name}_monitor.err'), 'w'))
    try:
        if b == 'iot':
            R = importlib.import_module('run_iot')
            R.CONTAINERS = {'correctness': (CLUSTER_NAME, 9042), 'benchmark': (CLUSTER_NAME, 9042)}
            sfx = '' if a.attempt == 1 else f'a{a.attempt}_'
            R.PREFIX = {'correctness': f'sl_s7_iotc_{s.lower()}_{sfx}', 'benchmark': f'sl_s7_iot_{s.lower()}_{sfx}'}
            R.subprocess = _NoStop()

            def materialize(cluster, vs, prefix, rows, sensors, covers, policy, out_, status):
                load, done = [], {}
                for v in vs:
                    ks = prefix + v['ks']
                    if ks in done:
                        continue
                    C4.disk_gate(int(fz['disk_gate_bytes'][b][s]), out_ / 'disk_checks.jsonl', f'before load {ks}')
                    ld = load_and_validate('iot', v, s, ks, logs, run['loads'])
                    load.append({'keyspace': ks, 'deployment': v['label'] if v['kind'] != 'baseline' else 'REFERENCE',
                                 'physical_writes': sum(ld['writes_per_table'].values()), 'load_seconds': ld['seconds'],
                                 'writes_per_second': round(sum(ld['writes_per_table'].values()) / max(ld['seconds'], 1e-9), 1)})
                    done[ks] = True; status(phase='load', keyspace=ks, seconds=ld['seconds'])
                return load, sorted(done)
            R.materialize = materialize
            if mode == 'correctness':
                proto = E.protocol(); E.protocol = lambda: proto
            (R.correctness if mode == 'correctness' else R.benchmark)(out)
        elif b == 'tpcx':
            V2 = REPO / 'tpcx_iot/v2_protocolo_v1'
            for p in (V2 / 'frozen_design', V2 / 'tpcx_v1'):
                sys.path.insert(0, str(p))
            M = importlib.import_module('measure')
            M.WORKLOAD['stations'] = STATIONS[s]                          # frozen generator, <= 500 stations
            if mode == 'benchmark':
                T = importlib.import_module('run_tpcx'); T.subprocess = _NoStop(); T.run(out)
            else:
                C4.set_consistency(); sys.argv = ['measure.py', '--out', str(out), '--smoke']; M.main()
        else:
            TS = REPO / 'tsbs/v2_protocolo_v1'
            for p in (TS / 'frozen_design', TS / 'tsbs_v1'):
                sys.path.insert(0, str(p))
            dsm = importlib.import_module('methodology.tsbs.stage9.dataset'); orig_lcd = dsm.load_cpu_dataset
            dsm.load_cpu_dataset = lambda path, max_observations: orig_lcd(path, max_observations=max(max_observations, HOSTS[s] * 216 + 1))
            M = importlib.import_module('measure')
            frozen_load_variant = M.load_variant                          # the loader's units must call the FROZEN function

            def tsbs_load_unit(self, proxy, v, scale, shard, first):     # same as loader6.Bench.tsbs_load_unit, bound to frozen_load_variant
                ds_ = self.load_cpu_dataset(LD.C.TMP / f'tsbs_shards/shard_{shard:04d}.txt.gz', max_observations=50000)
                return frozen_load_variant(proxy, proxy.keyspace_target, v, self.deps, self.writes, ds_, lambda **k: None)['physical_writes']
            LD.Bench.tsbs_load_unit = tsbs_load_unit                     # parent process only (spawned workers import the unpatched module)

            def load_variant(cluster, ks, v, deps, writes, ds, status):
                C4.disk_gate(int(fz['disk_gate_bytes'][b][s]), out.parent / f'{out.name}_disk_checks.jsonl', f'before load {ks}')
                ld = load_and_validate('tsbs', v, s, ks, logs, run['loads'])
                n = sum(ld['writes_per_table'].values())
                status(phase='load', variant=v['label'], seconds=ld['seconds'], writes=n)
                return {'variant': v['label'], 'keyspace': ks, 'physical_writes': n, 'load_seconds': ld['seconds'],
                        'writes_per_second': round(n / max(ld['seconds'], 1e-9), 1)}
            M.load_variant = load_variant
            S = importlib.import_module('run_tsbs'); S.subprocess = _NoStop()
            if mode == 'correctness':
                proto = E.protocol(); proto['repetitions']['repetitions'] = 1; E.protocol = lambda: proto
            S.run('nested', out)
        run['status'] = 'COMPLETE'
    except BaseException as exc:                                         # noqa: BLE001
        txt = repr(exc); run['error'] = txt; run['traceback'] = traceback.format_exc()
        if 'oracle mismatch' in txt or 'content validation failed' in txt:
            run['status'] = 'FAILED_CORRECTNESS'
        elif 'ABORT' in txt and any(k in txt for k in ('anon', 'OOM', 'MemAvailable', 'swap')):
            run['status'] = 'BLOCKED_MEMORY'
        elif 'ABORT' in txt and 'disk' in txt:
            run['status'] = 'BLOCKED_CAPACITY'
        else:
            run['status'] = 'FAILED_INFRASTRUCTURE'
    finally:
        Path(str(out.parent / f'{out.name}_monitor.csv') + '.stop').touch()
        try:
            mon.wait(timeout=180)
            run['monitor'] = json.loads(Path(str(out.parent / f'{out.name}_monitor.csv') + '.summary.json').read_text())
        except Exception:                                                # noqa: BLE001
            pass
        run['finished_utc'] = now(); atomic_dump(manifest, run)
    print('RUN7', b, s, mode, run['status'], run.get('error', '')[:300], flush=True)
    sys.exit(0 if run['status'] == 'COMPLETE' else 5)


if __name__ == '__main__':
    main()
